package payments

import (
	"context"
	"net/http"
	"strconv"

	"github.com/timermakov/abds-ermakov/internal/httpx"
	"github.com/timermakov/abds-ermakov/internal/model"
)

const (
	dayLayout      = "2006-01-02"
	datetimeLayout = "2006-01-02 15:04:05"
	defaultLimit   = 10
)

type Payments interface {
	Count(ctx context.Context, realtyID uint64) (int, error)
	List(ctx context.Context, realtyID uint64, limit int, offset int) ([]model.Payment, error)
}

type RealtyFinder interface {
	Exists(ctx context.Context, id uint64) (bool, error)
}

type paymentResponse struct {
	Price           uint64 `json:"price"`
	InvoiceDeadline string `json:"invoice_deadline"`
	CreatedAt       string `json:"created_at"`
}

type listResponse struct {
	Payments []paymentResponse `json:"payments"`
	Count    int               `json:"count"`
}

type ListHandler struct {
	payments Payments
	realties RealtyFinder
}

func NewListHandler(payments Payments, realties RealtyFinder) ListHandler {
	return ListHandler{payments: payments, realties: realties}
}

func (h ListHandler) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	realtyID, err := httpx.PathID(r, "id")
	if err != nil {
		httpx.InvalidParameter(w, "id")
		return
	}
	params := r.URL.Query()
	limit, ok := parsePage(params.Get("limit"), defaultLimit)
	if !ok {
		httpx.InvalidParameter(w, "limit")
		return
	}
	offset, ok := parsePage(params.Get("offset"), 0)
	if !ok {
		httpx.InvalidParameter(w, "offset")
		return
	}
	exists, err := h.realties.Exists(r.Context(), realtyID)
	if err != nil {
		httpx.Error(w, http.StatusInternalServerError, "internal error")
		return
	}
	if !exists {
		httpx.NotFound(w)
		return
	}
	count, err := h.payments.Count(r.Context(), realtyID)
	if err != nil {
		httpx.Error(w, http.StatusInternalServerError, "internal error")
		return
	}
	items, err := h.payments.List(r.Context(), realtyID, limit, offset)
	if err != nil {
		httpx.Error(w, http.StatusInternalServerError, "internal error")
		return
	}
	payments := make([]paymentResponse, 0, len(items))
	for _, item := range items {
		payments = append(payments, paymentResponse{
			Price:           item.Price,
			InvoiceDeadline: item.InvoiceDeadline.Format(dayLayout),
			CreatedAt:       item.CreatedAt.Format(datetimeLayout),
		})
	}
	httpx.JSON(w, http.StatusOK, listResponse{Payments: payments, Count: count})
}

func parsePage(value string, fallback int) (int, bool) {
	if value == "" {
		return fallback, true
	}
	number, err := strconv.Atoi(value)
	if err != nil || number < 0 {
		return 0, false
	}
	return number, true
}
