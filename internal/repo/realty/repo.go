package realty

import (
	"context"
	"database/sql"
	"errors"
	"fmt"
)

type Repo struct {
	db *sql.DB
}

func NewRepo(db *sql.DB) Repo {
	return Repo{db: db}
}

func (r Repo) Exists(ctx context.Context, id uint64) (bool, error) {
	const query = "SELECT 1 FROM dim_realty_dist WHERE id = ? LIMIT 1"
	var marker int
	err := r.db.QueryRowContext(ctx, query, id).Scan(&marker)
	if errors.Is(err, sql.ErrNoRows) {
		return false, nil
	}
	if err != nil {
		return false, fmt.Errorf("check realty %d: %w", id, err)
	}
	return true, nil
}
