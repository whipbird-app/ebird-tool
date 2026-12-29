/* Compact species rows. Species charts follow the hotspot month. */
function speciesChart(sp, month) {
  if (sp.monthly?.length !== 12 || !sp.monthly.every(Number.isFinite)) return '';
  const maximum=Math.max(sp.overallProb,...sp.monthly);
  const scale=maximum||1;
  const peak=sp.monthly.indexOf(Math.max(...sp.monthly));
  const flat=maximum===0||Math.max(...sp.monthly)-Math.min(...sp.monthly)<1e-12;
  const label=flat?'Chance is the same in each month.':`Chance in each month, highest in ${MONTH_FULL[peak]}.`;
  const bars=sp.monthly.map((value,index)=>`<i class="${month===index+1?'selected':''}" style="height:${100*value/scale}%"></i>`).join('');
  return `<div class="compact-month-chart" role="img" aria-label="${esc(label)}" data-average="${!month}" style="--selected-average:${100*sp.overallProb/scale}%">${bars}</div>`;
}

function card(row,month,site) {
  const sp=row.sp;
  const image=speciesImages[sp.taxonName||sp.name.replace(/ \(exotic\)$/,'')];
  const source=image?`<a class="species-photo-link" href="${esc(image.source)}" target="_blank" rel="noopener noreferrer"><img class="species-photo" src="${esc(image.src)}" alt="${esc(sp.name)}" loading="lazy" decoding="async"></a>`:'';
  const credit=image?`<span class="photo-credit">Photo: ${esc(image.author||'Wikimedia Commons contributor')} · <a href="${esc(image.license_url||image.source)}" target="_blank" rel="noopener noreferrer">${esc(image.license||'Wikimedia Commons')}</a> · cropped</span>`:'';
  const bounds=month?sp.monthlyIntervals?.[month-1]:sp.interval;
  const validBounds=bounds?.length===2&&bounds.every(Number.isFinite);
  const rangeLabel=validBounds?`${Math.round(100*bounds[0])}–${fmtPct(bounds[1])}`:'';
  const accessibleRange=validBounds?`, could be ${fmtPct(bounds[0])} to ${fmtPct(bounds[1])}`:'';
  const range=validBounds?`<div>chance <button class="text-button" type="button" data-show-range aria-haspopup="dialog">could be <b>${rangeLabel}</b></button></div>`:'';
  const rarity=isAllBirds()?'':`<div class="species-rarity-details"><span><b>${fmtSpeciesScore(row.contrib)}</b> <button class="text-button" type="button" data-show-rarity aria-haspopup="dialog">rarity points</button>${month?` in ${MONTHS[month-1]}`:''}</span><span><b>${fmtSpeciesScore(sp.rarity)}</b> <button class="text-button" type="button" data-show-rarity aria-haspopup="dialog">rarity weight</button></span></div>`;
  const key=esc(JSON.stringify([site.id,sp.name]));
  const name=esc(sp.name).replaceAll('/','/<wbr>');
  const chance=fmtPct(row.prob);
  return `<article class="species-card unified-card${row.focal?' species-card-focal':''}" data-site-id="${esc(site.id)}" data-species-key="${key}"${row.supporting?' data-supporting-card':''}><div class="species-row-photo">${source}</div><div class="species-row-middle"><div class="species-name">${name}</div>${speciesChart(sp,month)}</div><button class="species-chance text-button" type="button" data-show-uncertainty aria-haspopup="dialog" aria-label="${chance} chance${accessibleRange}. Explain chance">${chance}</button><details data-site-id="${esc(site.id)}" data-species-key="${key}"><summary><span>More ${reportChevron}</span><span class="species-row-month">${month?MONTHS[month-1]:'Avg'}</span></summary><div class="species-row-details">${range}${rarity}${credit}</div></details></article>`;
}
