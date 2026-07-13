package main

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func TestHandleHello(t *testing.T) {
	req := httptest.NewRequest(http.MethodGet, "/api/hello?name=Go", nil)
	rec := httptest.NewRecorder()

	handleHello(rec, req)

	if rec.Code != http.StatusOK {
		t.Fatalf("status = %d, want 200", rec.Code)
	}
	body := rec.Body.String()
	if !strings.Contains(body, "Go") {
		t.Fatalf("body = %q, want greeting with Go", body)
	}
}

func TestHandleEchoJSON(t *testing.T) {
	form := strings.NewReader("name=Test&message=hi")
	req := httptest.NewRequest(http.MethodPost, "/api/echo", form)
	req.Header.Set("Content-Type", "application/x-www-form-urlencoded")
	req.Header.Set("Accept", "application/json")
	rec := httptest.NewRecorder()

	handleEcho(rec, req)

	if rec.Code != http.StatusOK {
		t.Fatalf("status = %d, want 200", rec.Code)
	}
	if !strings.Contains(rec.Body.String(), `"name":"Test"`) {
		t.Fatalf("unexpected body: %s", rec.Body.String())
	}
}
