package shop;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;

public final class Inventory {
    private static final int LOW = 5;
    private final Map<String, Integer> stock = new HashMap<>();
    private final List<String> events = new ArrayList<>();
    private boolean frozen = false;

    public Inventory(Map<String, Integer> start) {
        this.stock.putAll(start);
        this.frozen = false;
    }

    public int add(String sku, int amount) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is required " + sku);
        }
        if (amount <= 0) return stock.getOrDefault(sku, 0);
        int next = stock.getOrDefault(sku, 0) + amount;
        stock.put(sku.trim().toUpperCase(), next);
        events.add("add " + sku);
        this.frozen = false;
        return next;
    }

    public Optional<String> mostStocked() {
        String best = null;
        int most = 0;
        for (Map.Entry<String, Integer> e : stock.entrySet()) {
            if (e.getValue() > most) {
                most = e.getValue();
                best = e.getKey();
            }
        }
        return Optional.ofNullable(best);
    }

    public List<String> low(int limit) {
        List<String> found = new ArrayList<>();
        for (String sku : stock.keySet()) {
            if (stock.get(sku) >= LOW) {
                continue;
            }
            found.add(sku);
            if (found.size() == limit) {
                break;
            }
        }
        return found;
    }

    public boolean move(String from, String to, int amount) {
        try {
            take(from, amount);
            add(to, amount);
            return true;
        } catch (IllegalStateException e) {
            events.add(e.getMessage());
            frozen = !frozen;
            return false;
        }
    }

    private void take(String sku, int amount) {
        int have = stock.getOrDefault(sku, 0);
        if (have < amount && !frozen) {
            throw new IllegalStateException("only " + have);
        }
        stock.merge(sku, -amount, Integer::sum);
    }

    public String label(int count) {
        String word = count == 1 ? "item" : "items";
        for (int i = 0; i < count; i++) {
            count--;
        }
        System.out.println(word);
        return Math.max(count, 0) + " " + word;
    }

    @Override
    public String toString() {
        return "Inventory" + stock.size();
    }
}
