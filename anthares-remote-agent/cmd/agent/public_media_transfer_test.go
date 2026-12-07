package main

import (
	"context"
	"crypto/sha256"
	"fmt"
	"io"
	"net/http"
	"os"
	"strings"
	"testing"
)

func TestPublicMediaTransferVerified(t *testing.T) {
	for _, tc := range []struct {
		name   string
		mutate bool
		exists bool
	}{{"new object", false, false}, {"existing object", false, true}, {"corrupted readback", true, false}} {
		t.Run(tc.name, func(t *testing.T) {
			const payload = "the entire media payload"
			key := fmt.Sprintf("%x", sha256.Sum256([]byte(payload)))
			const root = "https://objectstorage.sa-saopaulo-1.oraclecloud.com/p/"
			const suffix = "/n/namespace/b/bucket/o/ara-public-media/"
			var saved string
			if tc.exists {
				saved = payload
			}
			var calls []string
			client := &http.Client{Transport: mediaTestTransport(func(req *http.Request) (*http.Response, error) {
				calls = append(calls, req.Method)
				switch req.Method {
				case http.MethodPut:
					if req.URL.String() != root+"write-token"+suffix+key || req.Header.Get("If-None-Match") != "*" {
						t.Fatalf("unexpected write request: %v", req)
					}
					data, err := io.ReadAll(req.Body)
					req.Body.Close()
					if err != nil || string(data) != payload {
						t.Fatalf("invalid transfer: %q, %v", data, err)
					}
					if tc.exists {
						return transferResponse(http.StatusPreconditionFailed, ""), nil
					}
					saved = string(data)
					return transferResponse(http.StatusOK, ""), nil
				case http.MethodGet:
					if req.URL.String() != root+"read-token"+suffix+key {
						t.Fatalf("unexpected read request: %v", req)
					}
					if tc.mutate {
						saved = strings.Repeat("x", len(saved))
					}
					return transferResponse(http.StatusOK, saved), nil
				default:
					t.Fatalf("unexpected method %s", req.Method)
					return nil, nil
				}
			})}
			store, err := newPublicMediaStore(root+"write-token"+suffix, root+"read-token"+suffix, client)
			if err != nil {
				t.Fatal(err)
			}
			source := &http.Client{Transport: mediaTestTransport(func(*http.Request) (*http.Response, error) {
				return transferResponse(http.StatusOK, payload), nil
			})}
			result, err := transferPublicMediaWithClients(context.Background(), "https://upload.wikimedia.org/wikipedia/commons/a/ab/Original.webm", source, store)
			if tc.mutate {
				if err == nil || !strings.Contains(err.Error(), "integrity mismatch") {
					t.Fatalf("corrupt object accepted: %q, %v", result, err)
				}
			} else if err != nil || !strings.Contains(result, key) || !strings.Contains(result, `"readback_verified":true`) {
				t.Fatalf("missing verified receipt: %q, %v", result, err)
			}
			if strings.Join(calls, ",") != "PUT,GET" {
				t.Fatalf("unexpected calls %v", calls)
			}
		})
	}
}

func transferResponse(status int, body string) *http.Response {
	return &http.Response{
		StatusCode: status, ContentLength: int64(len(body)),
		Header: make(http.Header), Body: io.NopCloser(strings.NewReader(body)),
	}
}

func TestPublicMediaTransferRejectsMismatchedPrefix(t *testing.T) {
	const base = "https://objectstorage.sa-saopaulo-1.oraclecloud.com/p/token/n/ns/b/"
	const suffix = "/o/ara-public-media/"
	if _, err := newPublicMediaStore(base+"original"+suffix, base+"other"+suffix, &http.Client{}); err == nil {
		t.Fatal("accepted mismatched storage buckets")
	}
}

func TestPublicMediaTransferDisabled(t *testing.T) {
	t.Setenv("ANTHARES_PUBLIC_MEDIA_TRANSFER", "")
	_, err := dispatch(context.Background(), Config{}, Job{Type: "public_media_transfer"})
	if err == nil || err.Error() != "public media transfer disabled" {
		t.Fatalf("unexpected dispatch result: %v", err)
	}
}

func TestPublicMediaTransferWikimedia(t *testing.T) {
	if os.Getenv("ANTHARES_TEST_WIKIMEDIA_TRANSFER") != "1" {
		t.Skip("opt in to fetching complete photo and video from Wikimedia")
	}
	cases := []struct {
		path string
		hash string
		size int
	}{
		{"1/10/Daguerreotype_of_Edgar_Allan_Poe_1849.png", "574f0ec36b0399af9ca7a91ef043a938a91bba4732d6f26c1733fa9f1dfe86d6", 6794079},
		{"6/66/Public_domain_upload_demonstration.webm", "6630926c097e1e11e8663515dd27a80fa55e8e3039889db83f2a3b11d8933772", 9500335},
	}
	for _, tc := range cases {
		t.Run(tc.path, func(t *testing.T) {
			var stored string
			client := &http.Client{Transport: mediaTestTransport(func(req *http.Request) (*http.Response, error) {
				if req.Method == http.MethodPut {
					data, err := io.ReadAll(req.Body)
					req.Body.Close()
					if err != nil || len(data) != tc.size || fmt.Sprintf("%x", sha256.Sum256(data)) != tc.hash {
						t.Fatalf("transfer altered original bytes: len=%d sha256=%x err=%v", len(data), sha256.Sum256(data), err)
					}
					stored = string(data)
					return transferResponse(http.StatusCreated, ""), nil
				}
				return transferResponse(http.StatusOK, stored), nil
			})}
			base := "https://objectstorage.sa-saopaulo-1.oraclecloud.com/p/"
			prefix := "/n/ns/b/bucket/o/ara-public-media/"
			store, err := newPublicMediaStore(base+"writer"+prefix, base+"reader"+prefix, client)
			if err != nil {
				t.Fatal(err)
			}
			source, closeIdle := newPublicMediaClient()
			defer closeIdle()
			out, err := transferPublicMediaWithClients(context.Background(), "https://upload.wikimedia.org/wikipedia/commons/"+tc.path, source, store)
			if err != nil || !strings.Contains(out, tc.hash) {
				t.Fatalf("missing transfer evidence: %q %v", out, err)
			}
			t.Log(out)
		})
	}
}

func TestPublicMediaLiveOCI(t *testing.T) {
	if os.Getenv("ANTHARES_TEST_OCI_LIVE") != "1" {
		t.Skip("requires administrator-provisioned, disposable OCI test credentials")
	}
	for _, source := range []string{
		"https://upload.wikimedia.org/wikipedia/commons/1/10/Daguerreotype_of_Edgar_Allan_Poe_1849.png",
		"https://upload.wikimedia.org/wikipedia/commons/6/66/Public_domain_upload_demonstration.webm",
	} {
		result, err := transferPublicMedia(context.Background(), source)
		if err != nil {
			t.Fatal(err)
		}
		t.Log(result)
	}
}
