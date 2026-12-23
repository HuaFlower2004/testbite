// Package ledger keeps the balance of a few accounts.
package ledger

import (
	"errors"
	"fmt"
	"strings"

	"example.com/ledger/money"
)

var ErrFull = errors.New("ledger is full")

type Entry struct {
	Account string
	Cents   int64
}

type Ledger struct {
	Max     int
	entries []Entry
	hook    func(Entry)
}

func (l *Ledger) Post(account string, cents int64) (int, error) {
	name := strings.TrimSpace(account)
	if name == "" || cents == 0 {
		return 0, fmt.Errorf("bad entry %q", account)
	}
	if len(l.entries) >= l.Max {
		return 0, ErrFull
	}
	l.entries = append(l.entries, Entry{Account: name, Cents: cents})
	if l.hook != nil {
		l.hook(l.entries[len(l.entries)-1])
	}
	return len(l.entries), nil
}

func (l *Ledger) Balance(account string) int64 {
	var total int64
	for i := 0; i < len(l.entries); i++ {
		if l.entries[i].Account != account {
			continue
		}
		total += l.entries[i].Cents
	}
	return total
}

func (l *Ledger) Transfer(from, to string, cents int64) error {
	if _, err := l.Post(from, -cents); err != nil {
		return err
	}
	if _, err := l.Post(to, cents); err != nil {
		l.entries = l.entries[:len(l.entries)-1]
		return err
	}
	return nil
}

func (l *Ledger) Statement(account string) string {
	return account + ": " + money.Format(l.Balance(account))
}

func (l *Ledger) Reset() {
	l.entries = nil
}
