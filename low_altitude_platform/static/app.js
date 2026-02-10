async function fetchPlans() {
  const res = await fetch('/api/flight-plans');
  const plans = await res.json();
  const tbody = document.getElementById('plans');
  tbody.innerHTML = '';

  for (const p of plans) {
    const tr = document.createElement('tr');
    tr.innerHTML = `
      <td>${p.id}</td>
      <td>${p.drone_id}</td>
      <td>${p.operator}</td>
      <td>${p.altitude_limit}m</td>
      <td>${p.area_name}</td>
      <td class="status-${p.status}">${p.status}</td>
      <td>
        <select data-id="${p.id}">
          <option value="pending" ${p.status === 'pending' ? 'selected' : ''}>pending</option>
          <option value="approved" ${p.status === 'approved' ? 'selected' : ''}>approved</option>
          <option value="rejected" ${p.status === 'rejected' ? 'selected' : ''}>rejected</option>
        </select>
      </td>
    `;
    tbody.appendChild(tr);
  }

  document.querySelectorAll('select[data-id]').forEach((el) => {
    el.addEventListener('change', async (e) => {
      const id = e.target.getAttribute('data-id');
      const status = e.target.value;
      await fetch(`/api/flight-plans/${id}/status`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status }),
      });
      await fetchPlans();
    });
  });
}

async function fetchFences() {
  const res = await fetch('/api/geo-fences');
  const fences = await res.json();
  const tbody = document.getElementById('fences');
  tbody.innerHTML = '';
  for (const f of fences) {
    const tr = document.createElement('tr');
    tr.innerHTML = `<td>${f.name}</td><td>${f.max_altitude}m</td><td>${f.center_lat.toFixed(4)}, ${f.center_lng.toFixed(4)}</td><td>${f.radius_m}m</td>`;
    tbody.appendChild(tr);
  }
}

document.getElementById('planForm').addEventListener('submit', async (e) => {
  e.preventDefault();
  const form = new FormData(e.target);
  const payload = Object.fromEntries(form.entries());
  payload.altitude_limit = Number(payload.altitude_limit);

  const res = await fetch('/api/flight-plans', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  document.getElementById('result').textContent = res.ok ? `提交成功，计划 ID：${data.id}` : `提交失败：${data.error}`;
  if (res.ok) {
    e.target.reset();
    await fetchPlans();
  }
});

fetchPlans();
fetchFences();
