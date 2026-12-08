import { useState } from 'react';
import { resolveMediaUrl } from '../services/api';

const FALLBACK_SVG =
  'data:image/svg+xml;utf8,' +
  encodeURIComponent(
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 260" width="400" height="260">
      <rect width="400" height="260" fill="#f1f5f9"/>
      <circle cx="200" cy="115" r="44" fill="#cbd5e1"/>
      <text x="200" y="123" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="14" font-weight="700" fill="#475569">SmartFoodCourt</text>
      <text x="200" y="190" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="13" fill="#64748b">Fresh Kitchen Item</text>
    </svg>`
  );

export default function FoodImage({ src, alt, className = '' }) {
  const [failed, setFailed] = useState(false);
  const resolvedSrc = resolveMediaUrl(src);

  return (
    <img
      src={!resolvedSrc || failed ? FALLBACK_SVG : resolvedSrc}
      alt={alt}
      loading="lazy"
      onError={() => setFailed(true)}
      className={className}
    />
  );
}
