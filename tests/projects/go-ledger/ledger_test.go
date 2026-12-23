package ledger

import (
	"errors"
	"testing"
)

func TestPost(t *testing.T) {
	l := &Ledger{Max: 2}
	n, err := l.Post(" cash ", 100)
	if err != nil || n != 1 {
		t.Fatalf("got %d, %v", n, err)
	}
	if got := l.Balance("cash"); got != 100 {
		t.Errorf("balance %d", got)
	}
}

func TestPostRejects(t *testing.T) {
	l := &Ledger{Max: 1}
	if _, err := l.Post("", 5); err == nil {
		t.Error("no error for an empty name")
	}
	if _, err := l.Post("cash", 1); err != nil {
		t.Error(err)
	}
	if _, err := l.Post("cash", 1); !errors.Is(err, ErrFull) {
		t.Errorf("got %v", err)
	}
}

func TestTransfer(t *testing.T) {
	l := &Ledger{Max: 10}
	if err := l.Transfer("a", "b", 50); err != nil {
		t.Fatal(err)
	}
	if l.Balance("a") != -50 || l.Balance("b") != 50 {
		t.Error("wrong balances")
	}
}

func TestTransferRuns(t *testing.T) {
	l := &Ledger{Max: 1}
	l.Transfer("a", "b", 50)
}

func TestStatement(t *testing.T) {
	l := &Ledger{Max: 10}
	l.Post("a", 1234)
	if got := l.Statement("a"); got != "a: 12.34" {
		t.Error(got)
	}
}
