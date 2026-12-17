// Canonical fields accepted by the backend SchemaMapper. Leave a field empty
// to let alias detection resolve it automatically.
const CANONICAL_FIELDS = [
  ["CustomerID", "customer identifier"],
  ["InvoiceNo", "transaction / order id"],
  ["InvoiceDate", "timestamp"],
  ["Quantity", "quantity"],
  ["UnitPrice", "unit price"],
  ["StockCode", "product / SKU"],
  ["Description", "product name"],
  ["Country", "country"],
];

export default function ColumnMapping({ mapping, onChange }) {
  function update(field, value) {
    const next = { ...mapping };
    if (value.trim()) next[field] = value.trim();
    else delete next[field];
    onChange(next);
  }

  return (
    <details className="mapping">
      <summary>Column mapping (optional)</summary>
      <p className="muted">
        Map your source columns to the canonical schema. Unmapped fields are detected by alias.
      </p>
      <div className="grid">
        {CANONICAL_FIELDS.map(([field, hint]) => (
          <label key={field}>
            {field}
            <input
              placeholder={hint}
              value={mapping[field] ?? ""}
              onChange={(event) => update(field, event.target.value)}
            />
          </label>
        ))}
      </div>
    </details>
  );
}
