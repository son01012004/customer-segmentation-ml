// Metrics table for every (algorithm) run of one dataset.
const COLUMNS = [
  ["algorithm", "Algorithm"],
  ["status", "Status"],
  ["n_clusters", "Clusters"],
  ["noise_ratio", "Noise", (v) => `${(v * 100).toFixed(1)}%`],
  ["silhouette", "Silhouette", (v) => (v == null ? "–" : v.toFixed(3))],
  ["davies_bouldin", "DBI", (v) => (v == null ? "–" : v.toFixed(3))],
  ["calinski_harabasz", "CH", (v) => (v == null ? "–" : v.toFixed(1))],
  ["wcss", "WCSS", (v) => (v == null ? "–" : v.toFixed(1))],
  ["ari_stability", "ARI", (v) => (v == null ? "–" : v.toFixed(3))],
  ["ami_stability", "AMI", (v) => (v == null ? "–" : v.toFixed(3))],
  ["runtime_seconds", "Runtime (s)", (v) => v.toFixed(2)],
  ["peak_memory_mb", "Peak mem (MB)", (v) => v.toFixed(1)],
];

export default function AlgorithmTable({ rows }) {
  return (
    <div className="table-wrap">
      <h3>Algorithm metrics</h3>
      <table>
        <thead>
          <tr>
            {COLUMNS.map(([key, label]) => (
              <th key={key}>{label}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={`${row.algorithm}-${index}`} className={row.status.toLowerCase()}>
              {COLUMNS.map(([key, , format]) => {
                const value = row[key];
                const shown = format ? (value == null ? "–" : format(value)) : value;
                return <td key={key}>{shown}</td>;
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
