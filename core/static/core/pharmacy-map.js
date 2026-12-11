(() => {
  let locations = JSON.parse(document.getElementById('pharmacy-data').textContent);
  const map = document.getElementById('pharmacy-map');
  const caption = document.getElementById('map-caption');
  const external = document.getElementById('map-external');
  document.addEventListener('click', event => {
    const button=event.target.closest('.map-select');
    if (!button) return;
    const p = locations.find(item => String(item.id) === button.dataset.id);
    if (!p) { caption.textContent = 'Xaritada bu yozuv yo‘q / Нет точки'; return; }
    const lat = Number(p.latitude), lon = Number(p.longitude);
    if (!Number.isFinite(lat) || !Number.isFinite(lon) || Math.abs(lat)>90 || Math.abs(lon)>180) return;
    const bbox = [Math.max(-180,lon-.012),Math.max(-90,lat-.008),Math.min(180,lon+.012),Math.min(90,lat+.008)].join(',');
    const params = new URLSearchParams({bbox,layer:'mapnik',marker:`${lat},${lon}`});
    const iframe = document.createElement('iframe');
    iframe.title = 'OpenStreetMap'; iframe.src = `https://www.openstreetmap.org/export/embed.html?${params}`;
    iframe.referrerPolicy='no-referrer'; iframe.style.cssText='width:100%;height:370px;border:0';
    map.replaceChildren(iframe);
    caption.textContent = `${p.name}${p.demo?' · DEMO (shartli nuqta)':''} — ${p.address}`;
    external.href=`https://www.openstreetmap.org/?mlat=${lat}&mlon=${lon}#map=16/${lat}/${lon}`; external.hidden=false;
    map.scrollIntoView({behavior:'smooth',block:'center'});
  });
  const refresh=document.getElementById('stock-refresh');
  if (refresh) setInterval(async () => {
    if (document.hidden) return;
    try {
      const response=await fetch(window.location.href,{cache:'no-store',credentials:'same-origin'});
      if (!response.ok || response.redirected) throw new Error('Refresh unavailable');
      const doc=new DOMParser().parseFromString(await response.text(),'text/html');
      const next=doc.getElementById('stock-table');
      const data=doc.getElementById('pharmacy-data');
      if (!next || !data) throw new Error('Refresh unavailable');
      locations=JSON.parse(data.textContent);
      document.getElementById('stock-table').replaceChildren(...Array.from(next.childNodes));
      refresh.textContent='Qayta tekshirildi / Проверено: '+new Date().toLocaleTimeString();
    } catch (_) {
      const current=document.getElementById('stock-table');
      current.textContent='Qoldiqni qayta tekshirib bo‘lmadi. Sahifani yangilang. / Не удалось обновить остатки.';
      refresh.textContent='Yangilanish xatosi / Ошибка обновления';
    }
  },30000);
})();
