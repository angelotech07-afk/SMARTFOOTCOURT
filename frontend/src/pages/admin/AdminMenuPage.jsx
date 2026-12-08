import { useCallback, useEffect, useState } from 'react';
import { Award, FolderPlus, Pencil, Plus, Search, Trash2, Upload } from 'lucide-react';
import { api } from '../../services/api';
import { useToast } from '../../context/ToastContext';
import NativeDialog from '../../components/NativeDialog';
import FoodImage from '../../components/FoodImage';
import FoodTypeBadge from '../../components/FoodTypeBadge';

const EMPTY_ITEM = {
  category_id: '',
  subcategory: '',
  name: '',
  description: '',
  price: '',
  prep_time_minutes: 10,
  is_available: true,
  food_type: 'VEG',
  is_featured: false,
  tags: '',
  image_url: '',
  initial_stock: 50,
  daily_prepared_qty: 50,
};

export default function AdminMenuPage() {
  const { showToast } = useToast();
  const [categories, setCategories] = useState([]);
  const [subcategories, setSubcategories] = useState([]);
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);

  // Admin filters
  const [searchTerm, setSearchTerm] = useState('');
  const [catFilter, setCatFilter] = useState('all');
  const [foodTypeFilter, setFoodTypeFilter] = useState('ALL');
  const [availFilter, setAvailFilter] = useState('all');

  const [itemDialogOpen, setItemDialogOpen] = useState(false);
  const [editingItem, setEditingItem] = useState(null);
  const [itemForm, setItemForm] = useState(EMPTY_ITEM);
  const [uploadingImg, setUploadingImg] = useState(false);

  const [catDialogOpen, setCatDialogOpen] = useState(false);
  const [catName, setCatName] = useState('');
  const [catDesc, setCatDesc] = useState('');

  const [deleteTarget, setDeleteTarget] = useState(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (searchTerm.trim()) params.set('search', searchTerm.trim());
      if (catFilter !== 'all') params.set('category_id', catFilter);
      if (foodTypeFilter !== 'ALL') params.set('food_type', foodTypeFilter);
      if (availFilter !== 'all') params.set('availability', availFilter);
      params.set('sort_by', 'alphabetical');

      const [cats, subs, foods] = await Promise.all([
        api.get('/api/menu/categories?include_inactive=true'),
        api.get('/api/menu/subcategories'),
        api.get(`/api/menu/items?${params.toString()}`),
      ]);
      setCategories(cats);
      setSubcategories(subs);
      setItems(foods);
    } catch (err) {
      showToast(err.message, { type: 'error' });
    } finally {
      setLoading(false);
    }
  }, [searchTerm, catFilter, foodTypeFilter, availFilter, showToast]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const openCreateItem = () => {
    setEditingItem(null);
    setItemForm({ ...EMPTY_ITEM, category_id: categories[0]?.id || '' });
    setItemDialogOpen(true);
  };

  const openEditItem = (item) => {
    setEditingItem(item);
    setItemForm({
      category_id: item.category_id,
      subcategory: item.subcategory || '',
      name: item.name,
      description: item.description || '',
      price: String(item.price),
      prep_time_minutes: item.prep_time_minutes,
      is_available: item.is_available,
      food_type: item.food_type || (item.is_veg ? 'VEG' : 'NON_VEG'),
      is_featured: Boolean(item.is_featured),
      tags: item.tags || '',
      image_url: item.image_url || '',
      initial_stock: item.inventory?.current_stock ?? 50,
      daily_prepared_qty: item.inventory?.daily_prepared_qty ?? 50,
    });
    setItemDialogOpen(true);
  };

  const handleImageUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploadingImg(true);
    try {
      const fd = new FormData();
      fd.append('file', file);
      const res = await api.upload('/api/menu/upload-image', fd);
      setItemForm((prev) => ({ ...prev, image_url: res.image_url }));
      showToast('Food image uploaded.', { type: 'success' });
    } catch (err) {
      showToast(err.message, { type: 'error', title: 'Upload Failed' });
    } finally {
      setUploadingImg(false);
    }
  };

  const handleSaveItem = async (e) => {
    e.preventDefault();
    try {
      const payload = {
        category_id: Number(itemForm.category_id),
        subcategory: itemForm.subcategory.trim() || null,
        name: itemForm.name,
        description: itemForm.description || null,
        price: Number(itemForm.price).toFixed(2),
        prep_time_minutes: Number(itemForm.prep_time_minutes),
        is_available: Boolean(itemForm.is_available),
        food_type: itemForm.food_type,
        is_veg: itemForm.food_type === 'VEG',
        is_featured: Boolean(itemForm.is_featured),
        tags: itemForm.tags || null,
        image_url: itemForm.image_url || null,
      };
      if (editingItem) {
        await api.put(`/api/menu/items/${editingItem.id}`, {
          ...payload,
          current_stock: Number(itemForm.initial_stock),
          daily_prepared_qty: Number(itemForm.daily_prepared_qty),
        });
        showToast('Food item updated.', { type: 'success' });
      } else {
        await api.post('/api/menu/items', {
          ...payload,
          initial_stock: Number(itemForm.initial_stock),
          daily_prepared_qty: Number(itemForm.daily_prepared_qty),
        });
        showToast('New food item added.', { type: 'success' });
      }
      setItemDialogOpen(false);
      await loadAll();
    } catch (err) {
      showToast(err.message, { type: 'error', title: 'Save Error' });
    }
  };

  const handleToggleAvail = async (item) => {
    try {
      await api.put(`/api/menu/items/${item.id}`, { is_available: !item.is_available });
      showToast(`${item.name} marked ${!item.is_available ? 'available' : 'unavailable'}.`, { type: 'info' });
      await loadAll();
    } catch (err) {
      showToast(err.message, { type: 'error' });
    }
  };

  const handleToggleFeatured = async (item) => {
    try {
      await api.put(`/api/menu/items/${item.id}`, { is_featured: !item.is_featured });
      showToast(`${item.name} ${!item.is_featured ? 'marked Featured' : 'removed from Featured'}.`, { type: 'info' });
      await loadAll();
    } catch (err) {
      showToast(err.message, { type: 'error' });
    }
  };

  const confirmDeleteItem = async () => {
    if (!deleteTarget) return;
    try {
      const res = await api.delete(`/api/menu/items/${deleteTarget.id}`);
      showToast(res.message, { type: res.deleted ? 'success' : 'info' });
      setDeleteTarget(null);
      await loadAll();
    } catch (err) {
      showToast(err.message, { type: 'error' });
    }
  };

  const handleSaveCategory = async (e) => {
    e.preventDefault();
    try {
      await api.post('/api/menu/categories', {
        name: catName,
        description: catDesc || null,
        display_order: categories.length + 1,
        is_active: true,
      });
      setCatName('');
      setCatDesc('');
      setCatDialogOpen(false);
      showToast('Category added.', { type: 'success' });
      await loadAll();
    } catch (err) {
      showToast(err.message, { type: 'error' });
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Menu &amp; Category Management</h1>
          <p className="text-sm text-slate-500">
            Manage {categories.length} categories and {items.length} filtered menu records (changes sync immediately to Student Menu).
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => setCatDialogOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-800 hover:bg-slate-50"
          >
            <FolderPlus className="h-4 w-4" aria-hidden="true" />
            Add Category
          </button>
          <button
            type="button"
            onClick={openCreateItem}
            className="inline-flex items-center gap-1.5 rounded-xl bg-teal-600 px-4 py-2 text-xs font-semibold text-white hover:bg-teal-700"
          >
            <Plus className="h-4 w-4" aria-hidden="true" />
            Add Food Item
          </button>
        </div>
      </div>

      {/* Admin Search & Filters */}
      <search className="grid gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:grid-cols-2 lg:grid-cols-4">
        <div className="relative">
          <label htmlFor="adm-menu-search" className="visually-hidden">Search menu records</label>
          <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-slate-400" aria-hidden="true" />
          <input
            id="adm-menu-search"
            type="search"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Search item, subcategory..."
            className="w-full rounded-xl border border-slate-300 py-2 pr-3 pl-9 text-xs"
          />
        </div>

        <select
          aria-label="Filter by category"
          value={catFilter}
          onChange={(e) => setCatFilter(e.target.value)}
          className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium"
        >
          <option value="all">All Categories ({categories.length})</option>
          {categories.map((c) => (
            <option key={c.id} value={String(c.id)}>
              {c.name} ({c.item_count})
            </option>
          ))}
        </select>

        <select
          aria-label="Filter by food type"
          value={foodTypeFilter}
          onChange={(e) => setFoodTypeFilter(e.target.value)}
          className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium"
        >
          <option value="ALL">All Food Types</option>
          <option value="VEG">Veg</option>
          <option value="NON_VEG">Non-Veg</option>
          <option value="EGG">Egg</option>
        </select>

        <select
          aria-label="Filter by availability"
          value={availFilter}
          onChange={(e) => setAvailFilter(e.target.value)}
          className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium"
        >
          <option value="all">All Availability</option>
          <option value="available">Available Only</option>
          <option value="unavailable">Disabled Only</option>
        </select>
      </search>

      {/* Menu Table */}
      <div className="rounded-2xl border border-slate-200 bg-white shadow-sm">
        {loading ? (
          <div className="p-8 text-center text-sm text-slate-500">Loading menu items...</div>
        ) : items.length === 0 ? (
          <div className="p-10 text-center text-sm text-slate-500">No menu items match the current admin filters.</div>
        ) : (
          <div tabIndex={0} role="region" aria-labelledby="admin-menu-cap" className="table-wrapper max-h-[68vh]">
            <table className="w-full border-collapse text-left text-sm">
              <caption id="admin-menu-cap" className="visually-hidden">
                Canteen menu items and inventory
              </caption>
              <thead className="bg-slate-50 text-xs font-semibold text-slate-600 uppercase">
                <tr>
                  <th scope="col" className="px-4 py-3">Item &amp; Type</th>
                  <th scope="col" className="px-4 py-3">Category / Subcategory</th>
                  <th scope="col" className="px-4 py-3">Price</th>
                  <th scope="col" className="px-4 py-3">Stock / Prep</th>
                  <th scope="col" className="px-4 py-3">Featured</th>
                  <th scope="col" className="px-4 py-3">Availability</th>
                  <th scope="col" className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-3">
                        <FoodImage src={item.image_url} alt="" className="h-11 w-14 rounded-lg object-cover" />
                        <div>
                          <p className="font-bold text-slate-900">{item.name}</p>
                          <div className="mt-0.5 flex items-center gap-2">
                            <FoodTypeBadge foodType={item.food_type || (item.is_veg ? 'VEG' : 'NON_VEG')} />
                            <span className="text-xs text-slate-500">{item.prep_time_minutes} min</span>
                          </div>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3 text-xs">
                      <p className="font-semibold text-slate-800">{item.category_name}</p>
                      <p className="text-slate-500">{item.subcategory || '—'}</p>
                    </td>
                    <td className="px-4 py-3 font-bold text-slate-900">₹{Number(item.price).toFixed(2)}</td>
                    <td className="px-4 py-3 text-xs text-slate-700">
                      {item.inventory?.current_stock ?? 0} / {item.inventory?.daily_prepared_qty ?? 0}
                    </td>
                    <td className="px-4 py-3">
                      <button
                        type="button"
                        onClick={() => handleToggleFeatured(item)}
                        className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-semibold ${
                          item.is_featured
                            ? 'bg-amber-100 text-amber-900 hover:bg-amber-200'
                            : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                        }`}
                      >
                        <Award className="h-3 w-3" aria-hidden="true" />
                        {item.is_featured ? 'Featured' : 'Standard'}
                      </button>
                    </td>
                    <td className="px-4 py-3">
                      <button
                        type="button"
                        onClick={() => handleToggleAvail(item)}
                        className={`rounded-full px-3 py-1 text-xs font-semibold ${
                          item.is_available
                            ? 'bg-emerald-100 text-emerald-800 hover:bg-emerald-200'
                            : 'bg-rose-100 text-rose-800 hover:bg-rose-200'
                        }`}
                      >
                        {item.is_available ? 'Available' : 'Disabled'}
                      </button>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => openEditItem(item)}
                          aria-label={`Edit ${item.name}`}
                          className="rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-100"
                        >
                          <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
                        </button>
                        <button
                          type="button"
                          onClick={() => setDeleteTarget(item)}
                          aria-label={`Delete ${item.name}`}
                          className="rounded-lg border border-rose-200 p-2 text-rose-600 hover:bg-rose-50"
                        >
                          <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Add/Edit Food Item Dialog */}
      <NativeDialog
        open={itemDialogOpen}
        onClose={() => setItemDialogOpen(false)}
        wide
        title={editingItem ? `Edit Food Item — ${editingItem.name}` : 'Add New Food Item'}
      >
        <form onSubmit={handleSaveItem} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-3">
            <div>
              <label htmlFor="item-name" className="mb-1 block text-xs font-semibold text-slate-700">Item Name</label>
              <input
                id="item-name"
                type="text"
                required
                value={itemForm.name}
                onChange={(e) => setItemForm((p) => ({ ...p, name: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label htmlFor="item-cat" className="mb-1 block text-xs font-semibold text-slate-700">Main Category</label>
              <select
                id="item-cat"
                required
                value={itemForm.category_id}
                onChange={(e) => setItemForm((p) => ({ ...p, category_id: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              >
                {categories.map((c) => (
                  <option key={c.id} value={c.id}>{c.name}</option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="item-subcat" className="mb-1 block text-xs font-semibold text-slate-700">Subcategory</label>
              <input
                id="item-subcat"
                type="text"
                list="subcat-suggestions"
                value={itemForm.subcategory}
                onChange={(e) => setItemForm((p) => ({ ...p, subcategory: e.target.value }))}
                placeholder="e.g. South Indian Breakfast"
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
              <datalist id="subcat-suggestions">
                {subcategories.map((s) => (
                  <option key={s} value={s} />
                ))}
              </datalist>
            </div>
          </div>

          <div>
            <label htmlFor="item-desc" className="mb-1 block text-xs font-semibold text-slate-700">Description</label>
            <textarea
              id="item-desc"
              rows={2}
              value={itemForm.description}
              onChange={(e) => setItemForm((p) => ({ ...p, description: e.target.value }))}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-5">
            <div>
              <label htmlFor="item-type" className="mb-1 block text-xs font-semibold text-slate-700">Food Type</label>
              <select
                id="item-type"
                value={itemForm.food_type}
                onChange={(e) => setItemForm((p) => ({ ...p, food_type: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="VEG">VEG</option>
                <option value="NON_VEG">NON_VEG</option>
                <option value="EGG">EGG</option>
              </select>
            </div>
            <div>
              <label htmlFor="item-price" className="mb-1 block text-xs font-semibold text-slate-700">Price (₹)</label>
              <input
                id="item-price"
                type="number"
                step="0.01"
                min="1"
                required
                value={itemForm.price}
                onChange={(e) => setItemForm((p) => ({ ...p, price: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label htmlFor="item-prep" className="mb-1 block text-xs font-semibold text-slate-700">Prep Time (min)</label>
              <input
                id="item-prep"
                type="number"
                min="1"
                required
                value={itemForm.prep_time_minutes}
                onChange={(e) => setItemForm((p) => ({ ...p, prep_time_minutes: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label htmlFor="item-stock" className="mb-1 block text-xs font-semibold text-slate-700">Stock</label>
              <input
                id="item-stock"
                type="number"
                min="0"
                required
                value={itemForm.initial_stock}
                onChange={(e) => setItemForm((p) => ({ ...p, initial_stock: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label htmlFor="item-daily" className="mb-1 block text-xs font-semibold text-slate-700">Daily Prep</label>
              <input
                id="item-daily"
                type="number"
                min="0"
                required
                value={itemForm.daily_prepared_qty}
                onChange={(e) => setItemForm((p) => ({ ...p, daily_prepared_qty: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="item-img-upload" className="mb-1 block text-xs font-semibold text-slate-700">
                Upload Food Image (JPG/PNG/WEBP/SVG)
              </label>
              <div className="flex items-center gap-2">
                <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl border border-slate-300 bg-slate-50 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100">
                  <Upload className="h-3.5 w-3.5" aria-hidden="true" />
                  {uploadingImg ? 'Uploading...' : 'Choose File'}
                  <input id="item-img-upload" type="file" accept="image/*" onChange={handleImageUpload} className="hidden" />
                </label>
                {itemForm.image_url && (
                  <FoodImage src={itemForm.image_url} alt="Preview" className="h-9 w-12 rounded-lg border border-slate-200 object-cover" />
                )}
              </div>
            </div>

            <div className="flex items-end gap-5 pb-1">
              <label className="inline-flex items-center gap-2 text-sm font-medium">
                <input
                  type="checkbox"
                  checked={itemForm.is_featured}
                  onChange={(e) => setItemForm((p) => ({ ...p, is_featured: e.target.checked }))}
                  className="h-4 w-4 accent-amber-500"
                />
                Featured / Bestseller
              </label>
              <label className="inline-flex items-center gap-2 text-sm font-medium">
                <input
                  type="checkbox"
                  checked={itemForm.is_available}
                  onChange={(e) => setItemForm((p) => ({ ...p, is_available: e.target.checked }))}
                  className="h-4 w-4 accent-teal-600"
                />
                Available
              </label>
            </div>
          </div>

          <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
            <button
              type="button"
              onClick={() => setItemDialogOpen(false)}
              className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-700"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="rounded-xl bg-teal-600 px-5 py-2 text-xs font-bold text-white hover:bg-teal-700"
            >
              {editingItem ? 'Save Changes' : 'Create Item'}
            </button>
          </div>
        </form>
      </NativeDialog>

      {/* Add Category Dialog */}
      <NativeDialog open={catDialogOpen} onClose={() => setCatDialogOpen(false)} title="Create Food Category">
        <form onSubmit={handleSaveCategory} className="space-y-4">
          <div>
            <label htmlFor="cat-name" className="mb-1 block text-xs font-semibold text-slate-700">Category Name</label>
            <input
              id="cat-name"
              type="text"
              required
              value={catName}
              onChange={(e) => setCatName(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label htmlFor="cat-desc" className="mb-1 block text-xs font-semibold text-slate-700">Description</label>
            <input
              id="cat-desc"
              type="text"
              value={catDesc}
              onChange={(e) => setCatDesc(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setCatDialogOpen(false)} className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold">
              Cancel
            </button>
            <button type="submit" className="rounded-xl bg-teal-600 px-4 py-2 text-xs font-bold text-white">
              Add Category
            </button>
          </div>
        </form>
      </NativeDialog>

      {/* Delete Confirmation Dialog */}
      <NativeDialog
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        title="Confirm Item Deletion"
      >
        <p className="text-sm text-slate-600">
          Are you sure you want to delete <strong>{deleteTarget?.name}</strong>? Items with past orders will be archived (marked unavailable) to protect order history integrity.
        </p>
        <div className="mt-5 flex justify-end gap-2">
          <button
            type="button"
            autoFocus
            onClick={() => setDeleteTarget(null)}
            className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-700"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={confirmDeleteItem}
            className="rounded-xl bg-rose-600 px-4 py-2 text-xs font-bold text-white hover:bg-rose-700"
          >
            Delete / Archive
          </button>
        </div>
      </NativeDialog>
    </div>
  );
}
