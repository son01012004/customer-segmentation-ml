// Marketing brief summary: allocation, assumptions and limitations.
export default function MarketingPanel({ marketing }) {
  const allocation = [
    { name: "allocated", value: marketing.allocated_budget },
    { name: "unallocated", value: Math.max(marketing.total_budget - marketing.allocated_budget, 0) },
  ].filter((entry) => entry.value > 0);

  return (
    <div className="marketing">
      <h3>
        Marketing brief <span className="badge">{marketing.status}</span>
        <span className="badge muted-badge">binding: {String(marketing.binding)}</span>
      </h3>
      <p>
        Allocated {marketing.allocated_budget.toFixed(2)} of {marketing.total_budget.toFixed(2)}
      </p>
      <ul className="allocation">
        {allocation.map((entry) => (
          <li key={entry.name}>
            {entry.name}: {entry.value.toFixed(2)}
          </li>
        ))}
      </ul>
      <div className="two-col">
        <div>
          <h4>Assumptions</h4>
          <ul>
            {marketing.assumptions.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
        <div>
          <h4>Limitations</h4>
          <ul>
            {marketing.limitations.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}
