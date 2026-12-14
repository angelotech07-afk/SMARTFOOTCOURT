import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Award,
  Citrus,
  Clock,
  Coffee,
  Cookie,
  Croissant,
  CupSoda,
  Filter,
  Flame,
  IceCreamCone,
  Milk,
  Minus,
  MoonStar,
  Plus,
  RotateCcw,
  Search,
  ShoppingBag,
  Sparkles,
  Sunrise,
  Utensils,
  UtensilsCrossed,
} from 'lucide-react';
import { api } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { useCart } from '../../context/CartContext';
import { useToast } from '../../context/ToastContext';
import NativeDialog from '../../components/NativeDialog';
import FoodImage from '../../components/FoodImage';
import FoodTypeBadge from '../../components/FoodTypeBadge';

const CATEGORY_ICONS = {
  sunrise: Sunrise,
  utensils: Utensils,
  flame: Flame,
  croissant: Croissant,
  sparkles: Sparkles,
  cookie: Cookie,
  citrus: Citrus,
  milk: Milk,
  coffee: Coffee,
  'cup-soda': CupSoda,
  'ice-cream-cone': IceCreamCone,
  'moon-star': MoonStar,
};

const PRICE_OPTIONS = [
  { value: '', label: 'All Prices' },
  { value: 'under_30', label: 'Under ₹30' },
  { value: '30_to_60', label: '₹30 – ₹60' },
  { value: '60_to_100', label: '₹60 – ₹100' },
  { value: 'above_100', label: 'Above ₹100' },
];

const PREP_OPTIONS = [
  { value: '', label: 'Any Prep Time' },
  { value: '5', label: 'Under 5 min' },
  { value: '10', label: 'Under 10 min' },
  { value: '15', label: 'Under 15 min' },
];

const SORT_OPTIONS = [
  { value: 'popular', label: 'Most Popular' },
  { value: 'price_asc', label: 'Price: Low to High' },
  { value: 'price_desc', label: 'Price: High to Low' },
  { value: 'newest', label: 'Newest First' },
  { value: 'prep_time_asc', label: 'Prep Time: Fastest First' },
  { value: 'alphabetical', label: 'Alphabetical (A–Z)' },
];

export default function StudentMenuPage({ activeOrders = [] }) {
  const { user } = useAuth();
  const { items: cartItems, addItem, updateQuantity, count, total } = useCart();
  const { showToast } = useToast();

  const [categories, setCategories] = useState([]);
  const [subcategories, setSubcategories] = useState([]);
  const [menuItems, setMenuItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState('');
  const [showFiltersMobile, setShowFiltersMobile] = useState(false);

  // Filter state (sent to backend API so all filtering/sorting is DB-driven)
  const [searchTerm, setSearchTerm] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [selectedCategory, setSelectedCategory] = useState('all');
  const [selectedSubcategory, setSelectedSubcategory] = useState('');
  const [foodType, setFoodType] = useState('ALL');
  const [priceRange, setPriceRange] = useState('');
  const [availability, setAvailability] = useState('all');
  const [maxPrepTime, setMaxPrepTime] = useState('');
  const [sortBy, setSortBy] = useState('popular');

  const [detailItem, setDetailItem] = useState(null);

  useEffect(() => {
    const t = setTimeout(() => setDebouncedSearch(searchTerm.trim()), 200);
    return () => clearTimeout(t);
  }, [searchTerm]);

  useEffect(() => {
    api
      .get('/api/menu/categories')
      .then(setCategories)
      .catch((err) => showToast(err.message, { type: 'error', title: 'Categories Error' }));
  }, [showToast]);

  useEffect(() => {
    const subUrl =
      selectedCategory !== 'all'
        ? `/api/menu/subcategories?category_id=${selectedCategory}`
        : '/api/menu/subcategories';
    api
      .get(subUrl)
      .then((subs) => {
        setSubcategories(subs);
        if (selectedSubcategory && !subs.includes(selectedSubcategory)) {
          setSelectedSubcategory('');
        }
      })
      .catch(() => setSubcategories([]));
  }, [selectedCategory, selectedSubcategory]);

  const loadMenuItems = useCallback(async () => {
    setLoading(true);
    setErrorMsg('');
    try {
      const params = new URLSearchParams();
      if (debouncedSearch) params.set('search', debouncedSearch);
      if (selectedCategory !== 'all') params.set('category_id', selectedCategory);
      if (selectedSubcategory) params.set('subcategory', selectedSubcategory);
      if (foodType !== 'ALL') params.set('food_type', foodType);
      if (priceRange) params.set('price_range', priceRange);
      if (availability !== 'all') params.set('availability', availability);
      if (maxPrepTime) params.set('max_prep_time', maxPrepTime);
      if (sortBy) params.set('sort_by', sortBy);

      const foods = await api.get(`/api/menu/items?${params.toString()}`);
      setMenuItems(foods);
    } catch (err) {
      setErrorMsg(err.message || 'Failed to load menu items.');
      showToast(err.message, { type: 'error', title: 'Menu Load Error' });
    } finally {
      setLoading(false);
    }
  }, [
    debouncedSearch,
    selectedCategory,
    selectedSubcategory,
    foodType,
    priceRange,
    availability,
    maxPrepTime,
    sortBy,
    showToast,
  ]);

  useEffect(() => {
    loadMenuItems();
  }, [loadMenuItems]);

  const cartQtyMap = useMemo(() => {
    const map = {};
    for (const c of cartItems) map[c.id] = c.quantity;
    return map;
  }, [cartItems]);

  const hasActiveFilters = Boolean(
    searchTerm ||
      selectedCategory !== 'all' ||
      selectedSubcategory ||
      foodType !== 'ALL' ||
      priceRange ||
      availability !== 'all' ||
      maxPrepTime ||
      sortBy !== 'popular'
  );

  const clearAllFilters = () => {
    setSearchTerm('');
    setDebouncedSearch('');
    setSelectedCategory('all');
    setSelectedSubcategory('');
    setFoodType('ALL');
    setPriceRange('');
    setAvailability('all');
    setMaxPrepTime('');
    setSortBy('popular');
  };

  return (
    <div className="space-y-6">
      {/* Welcome Banner */}
      <section className="rounded-3xl bg-gradient-to-r from-slate-900 via-teal-900 to-emerald-800 p-6 text-white shadow-lg sm:p-7">
        <div className="flex flex-col justify-between gap-5 lg:flex-row lg:items-center">
          <div>
            <p className="inline-flex items-center gap-1.5 rounded-full bg-white/10 px-3 py-1 text-xs font-semibold text-teal-200">
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
              12 Categories • Pre-Order &amp; Instant QR Pickup
            </p>
            <h1 className="mt-2.5 text-2xl font-extrabold tracking-tight sm:text-3xl">
              Welcome, {user?.full_name?.split(' ')[0]}!
            </h1>
            <p className="mt-1 max-w-2xl text-sm text-slate-200">
              Select dishes, pay online to receive your QR pickup token &amp; rack number, and show your QR at the counter to collect.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {activeOrders.length > 0 && (
              <Link
                to="/student/orders"
                className="inline-flex items-center gap-2 rounded-2xl border border-emerald-400/50 bg-emerald-500/20 px-4 py-3 text-xs font-bold text-emerald-100 transition hover:bg-emerald-500/30"
              >
                My Pickup QR ({activeOrders.length})
              </Link>
            )}

            {count > 0 && (
              <Link
                to="/student/cart"
                className="inline-flex shrink-0 items-center justify-between gap-4 rounded-2xl bg-white px-5 py-3.5 text-slate-900 shadow-lg transition hover:bg-teal-50"
              >
                <div className="flex items-center gap-3">
                  <ShoppingBag className="h-5 w-5 text-teal-600" aria-hidden="true" />
                  <div>
                    <p className="text-xs font-semibold text-slate-500">{count} item(s) in cart</p>
                    <p className="text-base font-bold">₹{total.toFixed(2)}</p>
                  </div>
                </div>
                <span className="rounded-xl bg-teal-600 px-3 py-1.5 text-xs font-bold text-white">
                  Checkout
                </span>
              </Link>
            )}
          </div>
        </div>
      </section>

      {/* Search Bar & Category Navigation */}
      <search id="menu-catalogue" className="space-y-4 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:p-5">
        <div className="flex flex-col gap-3 md:flex-row md:items-center">
          <div className="relative flex-1">
            <label htmlFor="menu-search" className="visually-hidden">
              Search food menu by name, category, subcategory, or description
            </label>
            <Search className="pointer-events-none absolute top-3 left-3.5 h-4 w-4 text-slate-400" aria-hidden="true" />
            <input
              id="menu-search"
              type="search"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Search dosa, biryani, puff, shake, chaat, subcategory..."
              className="w-full rounded-xl border border-slate-300 py-2.5 pr-4 pl-10 text-sm text-slate-900"
            />
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* Food Type Pill Group */}
            <div className="inline-flex rounded-xl border border-slate-200 bg-slate-50 p-1" role="group" aria-label="Food type filter">
              {[
                { val: 'ALL', label: 'All' },
                { val: 'VEG', label: 'Veg' },
                { val: 'NON_VEG', label: 'Non-Veg' },
                { val: 'EGG', label: 'Egg' },
              ].map((ft) => (
                <button
                  key={ft.val}
                  type="button"
                  aria-pressed={foodType === ft.val}
                  onClick={() => setFoodType(ft.val)}
                  className={`rounded-lg px-3 py-1.5 text-xs font-bold transition ${
                    foodType === ft.val
                      ? ft.val === 'VEG'
                        ? 'bg-emerald-600 text-white'
                        : ft.val === 'NON_VEG'
                          ? 'bg-rose-600 text-white'
                          : ft.val === 'EGG'
                            ? 'bg-amber-500 text-slate-950'
                            : 'bg-slate-900 text-white'
                      : 'text-slate-600 hover:text-slate-900'
                  }`}
                >
                  {ft.label}
                </button>
              ))}
            </div>

            <button
              type="button"
              onClick={() => setShowFiltersMobile((v) => !v)}
              aria-expanded={showFiltersMobile}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 md:hidden"
            >
              <Filter className="h-3.5 w-3.5" aria-hidden="true" />
              More Filters
            </button>
          </div>
        </div>

        {/* 12 Category Icons Strip */}
        <div className="flex gap-2 overflow-x-auto pb-1.5" role="group" aria-label="12 Food Categories">
          <button
            type="button"
            onClick={() => setSelectedCategory('all')}
            aria-pressed={selectedCategory === 'all'}
            className={`inline-flex shrink-0 items-center gap-2 rounded-xl border px-3.5 py-2 text-xs font-semibold transition ${
              selectedCategory === 'all'
                ? 'border-slate-900 bg-slate-900 text-white shadow-xs'
                : 'border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100'
            }`}
          >
            <UtensilsCrossed className="h-3.5 w-3.5" aria-hidden="true" />
            All Menu
          </button>

          {categories.map((cat) => {
            const Icon = CATEGORY_ICONS[cat.icon_name] || Utensils;
            const active = selectedCategory === String(cat.id);
            return (
              <button
                key={cat.id}
                type="button"
                onClick={() => setSelectedCategory(String(cat.id))}
                aria-pressed={active}
                className={`inline-flex shrink-0 items-center gap-2 rounded-xl border px-3.5 py-2 text-xs font-semibold transition ${
                  active
                    ? 'border-teal-600 bg-teal-600 text-white shadow-xs'
                    : 'border-slate-200 bg-white text-slate-700 hover:border-teal-300 hover:bg-teal-50/50'
                }`}
              >
                <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                <span>{cat.name}</span>
                <span className={`rounded-full px-1.5 py-0.5 text-[10px] font-bold ${active ? 'bg-white/20 text-white' : 'bg-slate-100 text-slate-600'}`}>
                  {cat.item_count}
                </span>
              </button>
            );
          })}
        </div>

        {/* Advanced Multi-Filter Row */}
        <div className={`grid gap-3 border-t border-slate-100 pt-3 sm:grid-cols-2 lg:grid-cols-5 ${showFiltersMobile ? 'grid' : 'hidden md:grid'}`}>
          <div>
            <label htmlFor="filter-subcat" className="mb-1 block text-[11px] font-semibold text-slate-500 uppercase">
              Subcategory
            </label>
            <select
              id="filter-subcat"
              value={selectedSubcategory}
              onChange={(e) => setSelectedSubcategory(e.target.value)}
              className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-800"
            >
              <option value="">All Subcategories</option>
              {subcategories.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="filter-price" className="mb-1 block text-[11px] font-semibold text-slate-500 uppercase">
              Price Range
            </label>
            <select
              id="filter-price"
              value={priceRange}
              onChange={(e) => setPriceRange(e.target.value)}
              className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-800"
            >
              {PRICE_OPTIONS.map((p) => (
                <option key={p.value} value={p.value}>
                  {p.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="filter-avail" className="mb-1 block text-[11px] font-semibold text-slate-500 uppercase">
              Availability
            </label>
            <select
              id="filter-avail"
              value={availability}
              onChange={(e) => setAvailability(e.target.value)}
              className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-800"
            >
              <option value="all">All Items</option>
              <option value="available">Available Only</option>
              <option value="unavailable">Currently Unavailable</option>
            </select>
          </div>

          <div>
            <label htmlFor="filter-prep" className="mb-1 block text-[11px] font-semibold text-slate-500 uppercase">
              Preparation Time
            </label>
            <select
              id="filter-prep"
              value={maxPrepTime}
              onChange={(e) => setMaxPrepTime(e.target.value)}
              className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-800"
            >
              {PREP_OPTIONS.map((p) => (
                <option key={p.value} value={p.value}>
                  {p.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="filter-sort" className="mb-1 block text-[11px] font-semibold text-slate-500 uppercase">
              Sort By
            </label>
            <select
              id="filter-sort"
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value)}
              className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-800"
            >
              {SORT_OPTIONS.map((s) => (
                <option key={s.value} value={s.value}>
                  {s.label}
                </option>
              ))}
            </select>
          </div>
        </div>

        {/* Results Count + Clear All Filters */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3 text-xs">
          <p className="font-semibold text-slate-700" aria-live="polite">
            Showing <span className="font-extrabold text-teal-700">{menuItems.length}</span> matching food item{menuItems.length === 1 ? '' : 's'}
          </p>

          {hasActiveFilters && (
            <button
              type="button"
              onClick={clearAllFilters}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 font-semibold text-slate-700 hover:bg-slate-100"
            >
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              Clear All Filters
            </button>
          )}
        </div>
      </search>

      {/* Error State */}
      {errorMsg && (
        <div role="alert" className="flex items-center justify-between rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900">
          <span>{errorMsg}</span>
          <button
            type="button"
            onClick={loadMenuItems}
            className="rounded-xl bg-rose-600 px-3 py-1.5 text-xs font-bold text-white"
          >
            Retry
          </button>
        </div>
      )}

      {/* Menu Grid */}
      {loading ? (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {[1, 2, 3, 4, 5, 6, 7, 8].map((n) => (
            <div key={n} className="h-72 animate-pulse rounded-2xl bg-slate-200" />
          ))}
        </div>
      ) : menuItems.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-12 text-center">
          <p className="text-base font-bold text-slate-800">No food items match your selected filters.</p>
          <p className="mt-1 text-sm text-slate-500">
            Try resetting price, preparation time, or dietary filters to explore all 12 categories.
          </p>
          {hasActiveFilters && (
            <button
              type="button"
              onClick={clearAllFilters}
              className="mt-4 inline-flex items-center gap-1.5 rounded-xl bg-teal-600 px-4 py-2 text-xs font-bold text-white hover:bg-teal-700"
            >
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              Clear All Filters
            </button>
          )}
        </div>
      ) : (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {menuItems.map((item) => {
            const qty = cartQtyMap[item.id] || 0;
            const stock = item.inventory ? item.inventory.current_stock : 0;
            const isOutOfStock = stock <= 0;
            const available = item.is_available && !isOutOfStock;
            const isLowStock = available && Boolean(item.inventory?.is_low_stock);
            const isPopular = item.is_featured || item.popularity_score >= 180;

            return (
              <article
                key={item.id}
                className={`flex flex-col overflow-hidden rounded-2xl border bg-white shadow-sm transition ${
                  available ? 'border-slate-200 hover:-translate-y-0.5 hover:shadow-md' : 'border-slate-200 opacity-75'
                }`}
              >
                <button
                  type="button"
                  onClick={() => setDetailItem(item)}
                  aria-label={`View details for ${item.name}`}
                  className="group relative aspect-[16/10] w-full overflow-hidden bg-slate-100 text-left"
                >
                  <FoodImage
                    src={item.image_url}
                    alt={item.name}
                    className="h-full w-full object-cover transition duration-300 group-hover:scale-105"
                  />
                  <div className="absolute top-2.5 left-2.5 flex flex-wrap items-center gap-1.5">
                    <FoodTypeBadge foodType={item.food_type || (item.is_veg ? 'VEG' : 'NON_VEG')} />
                    {isPopular && (
                      <span className="inline-flex items-center gap-1 rounded-full bg-amber-400 px-2 py-0.5 text-[10px] font-extrabold text-slate-950 shadow-xs">
                        <Award className="h-3 w-3" aria-hidden="true" />
                        {item.is_featured ? 'Bestseller' : 'Popular'}
                      </span>
                    )}
                  </div>
                  {!available && (
                    <div className="absolute inset-0 flex items-center justify-center bg-slate-900/60">
                      <span className="rounded-full bg-white px-3.5 py-1 text-xs font-bold text-slate-900">
                        {!item.is_available ? 'Currently Unavailable' : 'OUT OF STOCK'}
                      </span>
                    </div>
                  )}
                </button>

                <div className="flex flex-1 flex-col justify-between p-4">
                  <div>
                    <div className="mb-1 flex flex-wrap items-center gap-1.5 text-[11px] font-semibold text-teal-700">
                      <span>{item.category_name}</span>
                      {item.subcategory && (
                        <>
                          <span className="text-slate-300">•</span>
                          <span className="text-slate-500">{item.subcategory}</span>
                        </>
                      )}
                    </div>
                    <div className="flex items-start justify-between gap-2">
                      <h2 className="text-sm font-bold text-slate-900">
                        <button
                          type="button"
                          onClick={() => setDetailItem(item)}
                          className="text-left hover:text-teal-700"
                        >
                          {item.name}
                        </button>
                      </h2>
                      <span className="shrink-0 text-sm font-extrabold text-teal-700">
                        ₹{Number(item.price).toFixed(2)}
                      </span>
                    </div>
                    <p className="mt-1 line-clamp-2 text-xs text-slate-600">{item.description}</p>
                  </div>

                  <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3">
                    <div className="flex flex-wrap items-center gap-2 text-[11px] text-slate-500">
                      <span className="inline-flex items-center gap-1">
                        <Clock className="h-3.5 w-3.5" aria-hidden="true" />
                        ~{item.prep_time_minutes}m
                      </span>
                      {isLowStock && (
                        <span className="rounded bg-amber-100 px-1.5 py-0.5 font-bold text-amber-900">
                          Only {stock} left
                        </span>
                      )}
                      {item.live_sales_count > 0 ? (
                        <span className="rounded bg-emerald-50 px-1.5 py-0.5 font-semibold text-emerald-700">
                          {item.live_sales_count} live orders
                        </span>
                      ) : item.sample_sales_count > 0 ? (
                        <span className="text-[10px] text-slate-400" title="Sample baseline demand">
                          {item.sample_sales_count} sample orders
                        </span>
                      ) : null}
                    </div>

                    {!available ? (
                      <span className="text-xs font-bold text-rose-600">
                        {!item.is_available ? 'Unavailable' : 'Out of Stock'}
                      </span>
                    ) : qty === 0 ? (
                      <button
                        type="button"
                        onClick={() => {
                          addItem(item, 1);
                          showToast(`Added ${item.name} to cart`, { type: 'success' });
                        }}
                        className="inline-flex items-center gap-1 rounded-xl bg-teal-600 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-teal-700"
                      >
                        <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                        Add
                      </button>
                    ) : (
                      <div className="inline-flex items-center gap-1 rounded-xl border border-teal-200 bg-teal-50 p-0.5">
                        <button
                          type="button"
                          onClick={() => updateQuantity(item.id, qty - 1)}
                          aria-label={`Decrease ${item.name} quantity`}
                          className="rounded-lg p-1.5 text-teal-800 hover:bg-teal-100"
                        >
                          <Minus className="h-3 w-3" aria-hidden="true" />
                        </button>
                        <span className="min-w-5 text-center text-xs font-bold text-teal-900">{qty}</span>
                        <button
                          type="button"
                          onClick={() => updateQuantity(item.id, Math.min(stock, qty + 1))}
                          aria-label={`Increase ${item.name} quantity`}
                          className="rounded-lg p-1.5 text-teal-800 hover:bg-teal-100"
                        >
                          <Plus className="h-3 w-3" aria-hidden="true" />
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}

      {/* Food Details Dialog */}
      <NativeDialog
        open={Boolean(detailItem)}
        onClose={() => setDetailItem(null)}
        wide
        title={detailItem ? detailItem.name : 'Food Details'}
      >
        {detailItem && (() => {
          const dQty = cartQtyMap[detailItem.id] || 0;
          const dStock = detailItem.inventory ? detailItem.inventory.current_stock : 0;
          const dAvail = detailItem.is_available && dStock > 0;
          return (
            <div className="grid gap-5 sm:grid-cols-2">
              <div className="relative aspect-[16/10] w-full overflow-hidden rounded-2xl border border-slate-200 bg-slate-100">
                <FoodImage
                  src={detailItem.image_url}
                  alt={detailItem.name}
                  className="h-full w-full object-cover"
                />
                <div className="absolute top-3 left-3">
                  <FoodTypeBadge foodType={detailItem.food_type || (detailItem.is_veg ? 'VEG' : 'NON_VEG')} />
                </div>
              </div>

              <div className="flex flex-col justify-between space-y-4">
                <div>
                  <p className="text-xs font-semibold text-teal-700">
                    {detailItem.category_name}
                    {detailItem.subcategory ? ` • ${detailItem.subcategory}` : ''}
                  </p>
                  <p className="mt-1 text-2xl font-extrabold text-slate-900">
                    ₹{Number(detailItem.price).toFixed(2)}
                  </p>
                  <p className="mt-2 text-sm leading-relaxed text-slate-600">
                    {detailItem.description}
                  </p>
                  <div className="mt-3 flex flex-wrap gap-2 text-xs text-slate-600">
                    <span className="inline-flex items-center gap-1 rounded-lg bg-slate-100 px-2.5 py-1 font-medium">
                      <Clock className="h-3.5 w-3.5 text-teal-700" aria-hidden="true" />
                      Prep ~{detailItem.prep_time_minutes} min
                    </span>
                    <span className={`rounded-lg px-2.5 py-1 font-semibold ${dAvail ? 'bg-emerald-50 text-emerald-700' : 'bg-rose-50 text-rose-700'}`}>
                      {dAvail ? `In Stock (${dStock} left)` : (!detailItem.is_available ? 'Currently Unavailable' : 'OUT OF STOCK')}
                    </span>
                  </div>
                </div>

                <div className="flex items-center justify-end gap-3 border-t border-slate-100 pt-3">
                  {!dAvail ? (
                    <span className="text-xs font-bold text-rose-600">Unavailable for order</span>
                  ) : dQty === 0 ? (
                    <button
                      type="button"
                      onClick={() => {
                        addItem(detailItem, 1);
                        showToast(`Added ${detailItem.name} to cart`, { type: 'success' });
                      }}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-teal-600 px-5 py-2.5 text-sm font-bold text-white hover:bg-teal-700"
                    >
                      <Plus className="h-4 w-4" aria-hidden="true" />
                      Add to Cart
                    </button>
                  ) : (
                    <div className="inline-flex items-center gap-2 rounded-xl border border-teal-200 bg-teal-50 p-1">
                      <button
                        type="button"
                        onClick={() => updateQuantity(detailItem.id, dQty - 1)}
                        aria-label={`Decrease ${detailItem.name} quantity`}
                        className="rounded-lg p-2 text-teal-800 hover:bg-teal-100"
                      >
                        <Minus className="h-4 w-4" aria-hidden="true" />
                      </button>
                      <span className="min-w-6 text-center text-sm font-bold text-teal-900">{dQty}</span>
                      <button
                        type="button"
                        onClick={() => updateQuantity(detailItem.id, Math.min(dStock, dQty + 1))}
                        aria-label={`Increase ${detailItem.name} quantity`}
                        className="rounded-lg p-2 text-teal-800 hover:bg-teal-100"
                      >
                        <Plus className="h-4 w-4" aria-hidden="true" />
                      </button>
                    </div>
                  )}
                </div>
              </div>
            </div>
          );
        })()}
      </NativeDialog>
    </div>
  );
}
