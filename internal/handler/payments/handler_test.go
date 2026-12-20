package payments

import (
	"context"
	"encoding/json"
	"errors"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"

	"github.com/timermakov/abds-ermakov/internal/model"
)

type fakePayments struct {
	items []model.Payment
	count int
	err   error
	calls int
}

func (f *fakePayments) Count(_ context.Context, _ uint64) (int, error) {
	if f.err != nil {
		return 0, f.err
	}
	return f.count, nil
}

func (f *fakePayments) List(_ context.Context, _ uint64, _ int, _ int) ([]model.Payment, error) {
	f.calls++
	return f.items, f.err
}

type fakeExists struct {
	found bool
	err   error
}

func (f *fakeExists) Exists(_ context.Context, _ uint64) (bool, error) {
	return f.found, f.err
}

func newRequest(target string, id string) *http.Request {
	req := httptest.NewRequest(http.MethodGet, target, nil)
	req.SetPathValue("id", id)
	return req
}

func paymentSample() model.Payment {
	return model.Payment{
		Price:           46500,
		InvoiceDeadline: time.Date(2026, 11, 10, 0, 0, 0, 0, time.UTC),
		CreatedAt:       time.Date(2026, 11, 5, 12, 0, 0, 0, time.UTC),
	}
}

func TestListHandlerReturnsPayments(t *testing.T) {
	handler := NewListHandler(&fakePayments{items: []model.Payment{paymentSample()}, count: 32}, &fakeExists{found: true})
	recorder := httptest.NewRecorder()
	handler.ServeHTTP(recorder, newRequest("/realty/1/payments?limit=10&offset=0", "1"))
	if recorder.Code != http.StatusOK {
		t.Fatalf("status = %d", recorder.Code)
	}
	var got listResponse
	if err := json.Unmarshal(recorder.Body.Bytes(), &got); err != nil {
		t.Fatalf("decode: %v", err)
	}
	if got.Count != 32 {
		t.Errorf("count = %d, want 32", got.Count)
	}
	if len(got.Payments) != 1 {
		t.Fatalf("payments = %d", len(got.Payments))
	}
	if got.Payments[0].Price != 46500 {
		t.Errorf("price = %d", got.Payments[0].Price)
	}
	if got.Payments[0].InvoiceDeadline != "2026-11-10" {
		t.Errorf("invoice_deadline = %q", got.Payments[0].InvoiceDeadline)
	}
	if got.Payments[0].CreatedAt != "2026-11-05 12:00:00" {
		t.Errorf("created_at = %q", got.Payments[0].CreatedAt)
	}
}

func TestListHandlerDefaultsWithoutParams(t *testing.T) {
	handler := NewListHandler(&fakePayments{items: []model.Payment{paymentSample()}, count: 1}, &fakeExists{found: true})
	recorder := httptest.NewRecorder()
	handler.ServeHTTP(recorder, newRequest("/realty/1/payments", "1"))
	if recorder.Code != http.StatusOK {
		t.Fatalf("status = %d", recorder.Code)
	}
}

func TestListHandlerEmptyPage(t *testing.T) {
	handler := NewListHandler(&fakePayments{items: nil, count: 0}, &fakeExists{found: true})
	recorder := httptest.NewRecorder()
	handler.ServeHTTP(recorder, newRequest("/realty/1/payments", "1"))
	if recorder.Code != http.StatusOK {
		t.Fatalf("status = %d", recorder.Code)
	}
	var got listResponse
	if err := json.Unmarshal(recorder.Body.Bytes(), &got); err != nil {
		t.Fatalf("decode: %v", err)
	}
	if got.Payments == nil || len(got.Payments) != 0 {
		t.Errorf("payments = %v, want empty slice", got.Payments)
	}
}

func TestListHandlerInvalidParams(t *testing.T) {
	cases := []struct {
		query     string
		parameter string
	}{
		{query: "limit=-1&offset=0", parameter: "limit"},
		{query: "limit=ten", parameter: "limit"},
		{query: "offset=-1", parameter: "offset"},
		{query: "offset=zero", parameter: "offset"},
	}
	for _, c := range cases {
		t.Run(c.parameter+c.query, func(t *testing.T) {
			handler := NewListHandler(&fakePayments{}, &fakeExists{found: true})
			recorder := httptest.NewRecorder()
			handler.ServeHTTP(recorder, newRequest("/realty/1/payments?"+c.query, "1"))
			if recorder.Code != http.StatusBadRequest {
				t.Fatalf("status = %d", recorder.Code)
			}
			var got struct {
				Message string `json:"message"`
			}
			if err := json.Unmarshal(recorder.Body.Bytes(), &got); err != nil {
				t.Fatalf("decode: %v", err)
			}
			want := "invalid \"" + c.parameter + "\" parameter"
			if got.Message != want {
				t.Errorf("message = %q, want %q", got.Message, want)
			}
		})
	}
}

func TestListHandlerUnknownRealty(t *testing.T) {
	handler := NewListHandler(&fakePayments{}, &fakeExists{found: false})
	recorder := httptest.NewRecorder()
	handler.ServeHTTP(recorder, newRequest("/realty/999999999/payments", "999999999"))
	if recorder.Code != http.StatusNotFound {
		t.Fatalf("status = %d", recorder.Code)
	}
	var got struct {
		Message string `json:"message"`
	}
	if err := json.Unmarshal(recorder.Body.Bytes(), &got); err != nil {
		t.Fatalf("decode: %v", err)
	}
	if got.Message == "" {
		t.Error("message is empty")
	}
}

func TestListHandlerRepoError(t *testing.T) {
	handler := NewListHandler(&fakePayments{err: errors.New("db down")}, &fakeExists{found: true})
	recorder := httptest.NewRecorder()
	handler.ServeHTTP(recorder, newRequest("/realty/1/payments", "1"))
	if recorder.Code != http.StatusInternalServerError {
		t.Fatalf("status = %d", recorder.Code)
	}
}
