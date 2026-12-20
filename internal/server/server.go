package server

import (
	"database/sql"
	"net/http"

	"github.com/timermakov/abds-ermakov/internal/config"
	paymentshandler "github.com/timermakov/abds-ermakov/internal/handler/payments"
	"github.com/timermakov/abds-ermakov/internal/handler/ping"
	readingshandler "github.com/timermakov/abds-ermakov/internal/handler/readings"
	"github.com/timermakov/abds-ermakov/internal/httpx"
	paymentsrepo "github.com/timermakov/abds-ermakov/internal/repo/payments"
	readingsrepo "github.com/timermakov/abds-ermakov/internal/repo/readings"
	realtyrepo "github.com/timermakov/abds-ermakov/internal/repo/realty"
)

func New(_ config.Config, db *sql.DB) http.Handler {
	mux := http.NewServeMux()
	realties := realtyrepo.NewRepo(db)
	mux.HandleFunc("GET /ping", ping.Handler)
	mux.Handle("GET /realty/{id}/readings", readingshandler.NewListHandler(readingsrepo.NewRepo(db), realties))
	mux.Handle("GET /realty/{id}/payments", paymentshandler.NewListHandler(paymentsrepo.NewRepo(db), realties))
	return httpx.Recover(mux)
}
