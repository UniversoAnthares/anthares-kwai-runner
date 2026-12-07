package main

import (
	"context"
	"crypto/sha256"
	"fmt"
	"io"
	"net/http"
	"net/netip"
	"net/url"
	"os"
	"strings"
	"testing"
)

func TestPublicMediaSource(t *testing.T) {
	for raw, allowed := range map[string]bool{
		"https://upload.wikimedia.org/wikipedia/commons/a/ab/Photo.jpg":                       true,
		"https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/Photo.jpg/200px-Photo.jpg": false,
		"https://upload.wikimedia.org/wikipedia/commons/%2e%2e/a.jpg":                         false,
		"https://upload.wikimedia.org.evil.example/wikipedia/commons/a.jpg":                   false,
		"http://upload.wikimedia.org/wikipedia/commons/a.jpg":                                 false,
		"https://name@upload.wikimedia.org/wikipedia/commons/a.jpg":                           false,
		"https://upload.wikimedia.org:1234/wikipedia/commons/a.jpg":                           false,
	} {
		u, err := url.Parse(raw)
		if err != nil {
			t.Fatal(err)
		}
		if got := validatePublicMediaURL(u) == nil; got != allowed {
			t.Errorf("%s allowed = %t, want %t", raw, got, allowed)
		}
	}
}

func TestPublicMediaNetworkBoundary(t *testing.T) {
	for _, address := range []string{"127.0.0.1", "::1", "169.254.169.254", "::ffff:10.0.0.1", "fd00::1", "100.64.0.1", "64:ff9b::a00:1", "240.0.0.1"} {
		if publicMediaIPAllowed(netip.MustParseAddr(address)) {
			t.Errorf("accepted non-public address %s", address)
		}
	}
	if !publicMediaIPAllowed(netip.MustParseAddr("8.8.8.8")) {
		t.Fatal("rejected globally routable address")
	}
}

type mediaTestTransport func(*http.Request) (*http.Response, error)

func (f mediaTestTransport) RoundTrip(req *http.Request) (*http.Response, error) {
	return f(req)
}

func TestPublicMediaIntegrityAndLimit(t *testing.T) {
	const payload = "original file bytes"
	client := &http.Client{Transport: mediaTestTransport(func(req *http.Request) (*http.Response, error) {
		return &http.Response{
			StatusCode: http.StatusOK, ContentLength: -1,
			Header: http.Header{"Content-Type": {"image/jpeg"}},
			Body:   io.NopCloser(strings.NewReader(payload)),
		}, nil
	})}
	const source = "https://upload.wikimedia.org/wikipedia/commons/a/ab/Photo.jpg"
	out, err := inspectPublicMediaWithClient(context.Background(), client, source, int64(len(payload)))
	if err != nil || !strings.Contains(out, fmt.Sprintf("%x", sha256.Sum256([]byte(payload)))) {
		t.Fatalf("expected original byte checksum, got %q, %v", out, err)
	}
	if _, err := inspectPublicMediaWithClient(context.Background(), client, source, int64(len(payload)-1)); err == nil {
		t.Fatal("accepted oversized streaming response")
	}
}

func TestPublicMediaJobDisabledByDefault(t *testing.T) {
	t.Setenv("ANTHARES_PUBLIC_MEDIA_INSPECT", "")
	_, err := dispatch(context.Background(), Config{}, Job{Type: "public_media_inspect"})
	if err == nil || err.Error() != "public media inspection disabled" {
		t.Fatalf("unexpected response for disabled job: %v", err)
	}
}

func TestPublicMediaWikimediaOriginal(t *testing.T) {
	source := os.Getenv("ANTHARES_TEST_WIKIMEDIA_ORIGINAL")
	want := os.Getenv("ANTHARES_TEST_WIKIMEDIA_SHA256")
	if source == "" || want == "" {
		t.Skip("set the original URL and independently computed SHA-256")
	}
	out, err := inspectPublicMedia(context.Background(), source)
	if err != nil || !strings.Contains(out, "\"sha256\":\""+want+"\"") {
		t.Fatalf("unexpected checksum evidence: %q, %v", out, err)
	}
	t.Log(out)
}
