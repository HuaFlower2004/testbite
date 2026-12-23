package ledger

import (
	"errors"
	"fmt"
	"log"
	"strings"
	"sync"
)

const maxEntries = 100

var ErrFull = errors.New("ledger is full")

type Entry struct {
	Account string
	Cents   int64
}

type Ledger struct {
	mu      sync.Mutex
	entries []Entry
	closed  bool
	hook    func(Entry)
}

func (l *Ledger) Post(account string, cents int64) (int, error) {
	l.mu.Lock()
	defer l.mu.Unlock()
	name := strings.ToLower(strings.TrimSpace(account))
	if name == "" || cents == 0 {
		return 0, fmt.Errorf("bad entry %q", account)
	}
	if len(l.entries) >= maxEntries {
		return len(l.entries), ErrFull
	}
	entry := Entry{Account: name, Cents: cents}
	l.entries = append(l.entries, entry)
	if l.hook != nil {
		l.hook(entry)
	}
	log.Printf("posted %s", name)
	return len(l.entries), nil
}

func (l *Ledger) Balance(account string) (total int64) {
	for i := 0; i < len(l.entries); i++ {
		if l.entries[i].Account != account {
			continue
		}
		total += l.entries[i].Cents
	}
	return total
}

func (l *Ledger) Transfer(from, to string, cents int64) error {
	if cents <= 0 {
		return errors.New("amount must be positive")
	}
	if _, err := l.Post(from, -cents); err != nil {
		return fmt.Errorf("debit: %w", err)
	}
	if _, err := l.Post(to, cents); err != nil {
		l.undo(from, to)
		return err
	}
	l.closed = false
	return nil
}

func (l *Ledger) undo(from, to string) {
	if n := len(l.entries); n > 0 && l.entries[n-1].Account == from {
		l.entries = l.entries[:n-1]
	} else {
		l.closed = true
	}
}

func Split(cents int64, parts int) []int64 {
	if parts <= 0 {
		return nil
	}
	out := make([]int64, parts)
	rest := cents % int64(parts)
	for i := range out {
		out[i] = cents / int64(parts)
		if int64(i) < rest {
			out[i]++
		}
	}
	return out
}

func Largest(entries []Entry) (Entry, bool) {
	var best Entry
	for _, e := range entries {
		if e.Cents > best.Cents {
			best = e
		}
	}
	return best, best.Cents > 0
}

func kinds() []string {
	return []string{"debit", "credit"}
}
