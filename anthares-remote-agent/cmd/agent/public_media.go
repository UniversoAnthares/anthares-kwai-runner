package main

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
	"net/http"
	"net/netip"
	"net/url"
	"strings"
	"time"
)

const publicMediaLimit = 32 << 20

// The initial source is deliberately confined to Wikimedia's original-file host.
func validatePublicMediaURL(u *url.URL) error {
	if u.Scheme != "https" || !strings.EqualFold(u.Host, "upload.wikimedia.org") ||
		u.User != nil || u.Fragment != "" || u.RawQuery != "" ||
		!strings.HasPrefix(u.Path, "/wikipedia/commons/") {
		return errors.New("unsupported public media URL")
	}
	for _, segment := range strings.Split(u.Path, "/") {
		if segment == "thumb" || segment == "." || segment == ".." {
			return errors.New("an original Wikimedia Commons file URL is required")
		}
	}
	return nil
}

var publicMediaBlockedNetworks = []netip.Prefix{
	netip.MustParsePrefix("100.64.0.0/10"),
	netip.MustParsePrefix("192.0.0.0/24"),
	netip.MustParsePrefix("198.18.0.0/15"),
	netip.MustParsePrefix("240.0.0.0/4"),
	netip.MustParsePrefix("64:ff9b::/96"),
	netip.MustParsePrefix("2002::/16"),
	netip.MustParsePrefix("2001::/32"),
}

func publicMediaIPAllowed(ip netip.Addr) bool {
	ip = ip.Unmap()
	if !ip.IsGlobalUnicast() || ip.IsPrivate() {
		return false
	}
	for _, prefix := range publicMediaBlockedNetworks {
		if prefix.Contains(ip) {
			return false
		}
	}
	return true
}

func dialPublicMedia(ctx context.Context, network, address string) (net.Conn, error) {
	host, port, err := net.SplitHostPort(address)
	if err != nil || !strings.EqualFold(host, "upload.wikimedia.org") || port != "443" {
		return nil, errors.New("unsupported public media connection")
	}
	addrs, err := net.DefaultResolver.LookupNetIP(ctx, "ip", host)
	if err != nil {
		return nil, err
	}
	for _, addr := range addrs {
		if !publicMediaIPAllowed(addr) {
			return nil, errors.New("non-public public media DNS result")
		}
	}
	dialer := net.Dialer{Timeout: 5 * time.Second}
	for _, addr := range addrs {
		conn, dialErr := dialer.DialContext(ctx, network, net.JoinHostPort(addr.String(), port))
		if dialErr == nil {
			return conn, nil
		}
	}
	return nil, errors.New("could not connect to public media host")
}

func inspectPublicMedia(ctx context.Context, rawURL string) (string, error) {
	transport := &http.Transport{
		DialContext:         dialPublicMedia,
		TLSHandshakeTimeout: 5 * time.Second,
		DisableCompression:  true,
	}
	defer transport.CloseIdleConnections()
	client := &http.Client{
		Transport: transport,
		Timeout:   35 * time.Second,
		CheckRedirect: func(req *http.Request, via []*http.Request) error {
			if len(via) >= 4 {
				return errors.New("too many public media redirects")
			}
			return validatePublicMediaURL(req.URL)
		},
	}
	return inspectPublicMediaWithClient(ctx, client, rawURL, publicMediaLimit)
}

func inspectPublicMediaWithClient(ctx context.Context, client *http.Client, rawURL string, limit int64) (string, error) {
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, rawURL, nil)
	if err != nil {
		return "", errors.New("invalid public media URL")
	}
	if err := validatePublicMediaURL(req.URL); err != nil {
		return "", err
	}
	req.Header.Set("User-Agent", "AntharesRemoteAgent-PublicMedia/1.0 (+https://anthares.us/)")
	resp, err := client.Do(req)
	if err != nil {
		return "", err
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return "", fmt.Errorf("public media returned HTTP %d", resp.StatusCode)
	}
	if resp.ContentLength > limit || resp.Header.Get("Content-Encoding") != "" {
		return "", errors.New("unsupported public media size or encoding")
	}
	hash := sha256.New()
	size, err := io.Copy(hash, io.LimitReader(resp.Body, limit+1))
	if err != nil {
		return "", err
	}
	if size == 0 || size > limit || (resp.ContentLength >= 0 && size != resp.ContentLength) {
		return "", errors.New("invalid public media length")
	}
	out, err := json.Marshal(struct {
		SHA256      string `json:"sha256"`
		Bytes       int64  `json:"bytes"`
		ContentType string `json:"content_type"`
	}{hex.EncodeToString(hash.Sum(nil)), size, resp.Header.Get("Content-Type")})
	return string(out), err
}
