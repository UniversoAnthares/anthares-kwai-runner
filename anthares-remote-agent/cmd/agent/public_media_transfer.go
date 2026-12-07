package main

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
	"net/http"
	"net/url"
	"os"
	"regexp"
	"strings"
	"time"
)

var (
	publicMediaTransferSlot = make(chan struct{}, 1)
	ociMediaHost            = regexp.MustCompile(`^objectstorage\.[a-z0-9-]+\.oraclecloud\.com$`)
	ociMediaPath            = regexp.MustCompile(`^/p/[A-Za-z0-9._~-]+/n/([A-Za-z0-9_-]+)/b/([A-Za-z0-9_.-]+)/o/(ara-public-media/)$`)
)

type publicMediaStore struct {
	write  *url.URL
	read   *url.URL
	client *http.Client
}

func newPublicMediaStore(write, read string, client *http.Client) (publicMediaStore, error) {
	var endpoints [2]*url.URL
	var objectRoots [2]string
	for i, value := range []string{write, read} {
		u, err := url.Parse(value)
		if err != nil || u.Scheme != "https" || !ociMediaHost.MatchString(u.Host) ||
			u.User != nil || u.RawQuery != "" || u.ForceQuery || u.Fragment != "" || u.RawPath != "" {
			return publicMediaStore{}, errors.New("invalid OCI media endpoint")
		}
		m := ociMediaPath.FindStringSubmatch(u.Path)
		if m == nil {
			return publicMediaStore{}, errors.New("OCI media endpoint requires a dedicated object prefix")
		}
		endpoints[i] = u
		objectRoots[i] = u.Host + "/" + strings.Join(m[1:], "/")
	}
	if objectRoots[0] != objectRoots[1] {
		return publicMediaStore{}, errors.New("OCI writer and reader must address the same prefix")
	}
	return publicMediaStore{write: endpoints[0], read: endpoints[1], client: client}, nil
}

func transferPublicMedia(ctx context.Context, source string) (string, error) {
	if os.Getenv("ANTHARES_PUBLIC_MEDIA_TRANSFER") != "1" {
		return "", errors.New("public media transfer disabled")
	}
	select {
	case publicMediaTransferSlot <- struct{}{}:
		defer func() { <-publicMediaTransferSlot }()
	default:
		return "", errors.New("public media transfer already running")
	}
	transport := &http.Transport{
		DialContext: func(ctx context.Context, network, address string) (net.Conn, error) {
			host, port, err := net.SplitHostPort(address)
			if err != nil || port != "443" || !ociMediaHost.MatchString(host) {
				return nil, errors.New("unsupported OCI media connection")
			}
			return dialPublicMediaHost(ctx, network, host, port)
		},
		DisableCompression:  true,
		TLSHandshakeTimeout: 5 * time.Second,
	}
	defer transport.CloseIdleConnections()
	ociClient := &http.Client{
		Transport:     transport,
		Timeout:       35 * time.Second,
		CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse },
	}
	store, err := newPublicMediaStore(os.Getenv("ANTHARES_MEDIA_OCI_WRITE_PREFIX"), os.Getenv("ANTHARES_MEDIA_OCI_READ_PREFIX"), ociClient)
	if err != nil {
		return "", err
	}
	sourceClient, closeIdle := newPublicMediaClient()
	defer closeIdle()
	return transferPublicMediaWithClients(ctx, source, sourceClient, store)
}

func transferPublicMediaWithClients(ctx context.Context, source string, sourceClient *http.Client, store publicMediaStore) (string, error) {
	var media bytes.Buffer
	meta, err := readPublicMedia(ctx, sourceClient, source, publicMediaLimit, &media)
	if err != nil {
		return "", err
	}
	// Stable object identity allows an uncertain prior PUT to be reconciled without overwrite.
	key := meta.SHA256
	req, err := mediaObjectRequest(ctx, http.MethodPut, store.write, key, bytes.NewReader(media.Bytes()))
	if err != nil {
		return "", err
	}
	req.Header.Set("If-None-Match", "*")
	req.Header.Set("Content-Type", "application/octet-stream")
	resp, err := store.client.Do(req)
	if err != nil {
		// Do not emit the underlying URL, which contains the storage credential.
		return "", errors.New("OCI media PUT state uncertain; reconcile before retry")
	}
	resp.Body.Close()
	switch resp.StatusCode {
	case http.StatusOK, http.StatusCreated, http.StatusNoContent, http.StatusPreconditionFailed:
	case http.StatusTooManyRequests:
		return "", errors.New("OCI media quota exceeded (HTTP 429)")
	default:
		return "", fmt.Errorf("OCI media PUT returned HTTP %d", resp.StatusCode)
	}
	if err := store.verifyReadback(ctx, key, meta); err != nil {
		return "", err
	}
	out, err := json.Marshal(struct {
		publicMediaMetadata
		ObjectKey        string `json:"object_key"`
		ReadbackVerified bool   `json:"readback_verified"`
	}{meta, "ara-public-media/" + key, true})
	return string(out), err
}

func mediaObjectRequest(ctx context.Context, method string, endpoint *url.URL, key string, body io.Reader) (*http.Request, error) {
	object := *endpoint
	object.Path += key
	req, err := http.NewRequestWithContext(ctx, method, object.String(), body)
	if err != nil {
		return nil, errors.New("invalid OCI media request")
	}
	return req, nil
}

func (store publicMediaStore) verifyReadback(ctx context.Context, key string, meta publicMediaMetadata) error {
	req, err := mediaObjectRequest(ctx, http.MethodGet, store.read, key, nil)
	if err != nil {
		return err
	}
	resp, err := store.client.Do(req)
	if err != nil {
		return errors.New("OCI media readback failed")
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK || resp.Header.Get("Content-Encoding") != "" {
		return fmt.Errorf("OCI media readback refused or encoded (HTTP %d)", resp.StatusCode)
	}
	hash := sha256.New()
	count, err := io.Copy(hash, io.LimitReader(resp.Body, meta.Bytes+1))
	if err != nil || count != meta.Bytes || hex.EncodeToString(hash.Sum(nil)) != meta.SHA256 {
		return errors.New("OCI media readback integrity mismatch")
	}
	return nil
}
