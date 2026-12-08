import { createContext, useCallback, useContext, useMemo, useState } from 'react';

const CartContext = createContext(null);
const CART_KEY = 'smartcanteen_cart_v1';

function loadInitialCart() {
  try {
    const raw = localStorage.getItem(CART_KEY);
    return raw ? JSON.parse(raw) : [];
  } catch {
    return [];
  }
}

export function CartProvider({ children }) {
  const [items, setItems] = useState(loadInitialCart);

  const persist = (next) => {
    setItems(next);
    localStorage.setItem(CART_KEY, JSON.stringify(next));
  };

  const addItem = useCallback((foodItem, delta = 1) => {
    setItems((prev) => {
      const existing = prev.find((i) => i.id === foodItem.id);
      let next;
      if (existing) {
        const newQty = Math.min(50, existing.quantity + delta);
        next = newQty <= 0
          ? prev.filter((i) => i.id !== foodItem.id)
          : prev.map((i) => (i.id === foodItem.id ? { ...i, quantity: newQty } : i));
      } else if (delta > 0) {
        next = [
          ...prev,
          {
            id: foodItem.id,
            name: foodItem.name,
            price: Number(foodItem.price),
            image_url: foodItem.image_url,
            is_veg: foodItem.is_veg,
            prep_time_minutes: foodItem.prep_time_minutes,
            quantity: delta,
          },
        ];
      } else {
        next = prev;
      }
      localStorage.setItem(CART_KEY, JSON.stringify(next));
      return next;
    });
  }, []);

  const updateQuantity = useCallback((foodItemId, quantity) => {
    setItems((prev) => {
      const next = quantity <= 0
        ? prev.filter((i) => i.id !== foodItemId)
        : prev.map((i) => (i.id === foodItemId ? { ...i, quantity: Math.min(50, quantity) } : i));
      localStorage.setItem(CART_KEY, JSON.stringify(next));
      return next;
    });
  }, []);

  const clearCart = useCallback(() => {
    persist([]);
  }, []);

  const totals = useMemo(() => {
    const subtotal = items.reduce((acc, item) => acc + Number(item.price) * item.quantity, 0);
    const tax = Number((subtotal * 0.05).toFixed(2));
    const total = Number((subtotal + tax).toFixed(2));
    const count = items.reduce((acc, item) => acc + item.quantity, 0);
    return { subtotal: Number(subtotal.toFixed(2)), tax, total, count };
  }, [items]);

  return (
    <CartContext.Provider value={{ items, addItem, updateQuantity, clearCart, ...totals }}>
      {children}
    </CartContext.Provider>
  );
}

export function useCart() {
  const ctx = useContext(CartContext);
  if (!ctx) throw new Error('useCart must be used inside CartProvider');
  return ctx;
}
