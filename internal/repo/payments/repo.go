package payments

import (
	"context"
	"database/sql"
	"fmt"

	"github.com/timermakov/abds-ermakov/internal/model"
)

type Repo struct {
	db *sql.DB
}

func NewRepo(db *sql.DB) Repo {
	return Repo{db: db}
}

func (r Repo) Count(ctx context.Context, realtyID uint64) (int, error) {
	const query = "SELECT count() FROM fact_payments_dist WHERE realty_id = ?"
	var count int
	if err := r.db.QueryRowContext(ctx, query, realtyID).Scan(&count); err != nil {
		return 0, fmt.Errorf("count payments of realty %d: %w", realtyID, err)
	}
	return count, nil
}

func (r Repo) List(ctx context.Context, realtyID uint64, limit int, offset int) ([]model.Payment, error) {
	const query = "SELECT price, invoice_deadline, created_at FROM fact_payments_dist WHERE realty_id = ? ORDER BY created_at DESC LIMIT ? OFFSET ?"
	rows, err := r.db.QueryContext(ctx, query, realtyID, limit, offset)
	if err != nil {
		return nil, fmt.Errorf("list payments of realty %d: %w", realtyID, err)
	}
	defer func() {
		_ = rows.Close()
	}()
	var result []model.Payment
	for rows.Next() {
		var payment model.Payment
		if err := rows.Scan(&payment.Price, &payment.InvoiceDeadline, &payment.CreatedAt); err != nil {
			return nil, fmt.Errorf("scan payment: %w", err)
		}
		result = append(result, payment)
	}
	if err := rows.Err(); err != nil {
		return nil, fmt.Errorf("iterate payments: %w", err)
	}
	return result, nil
}
