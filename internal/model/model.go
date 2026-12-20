package model

import "time"

type Reading struct {
	RealtyID    uint64
	UserID      uint64
	TariffID    uint64
	GaugeID     uint64
	ReadingDate time.Time
	DayKW       uint32
	NightKW     uint32
	CreatedAt   time.Time
}

type Payment struct {
	Price           uint64
	InvoiceDeadline time.Time
	CreatedAt       time.Time
}
