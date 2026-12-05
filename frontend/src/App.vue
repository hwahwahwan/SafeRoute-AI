<script setup lang="ts">
import { ref, watch, onMounted, onUnmounted, nextTick } from 'vue'
import maplibregl, { type GeoJSONSource, type Map as MapType, type Marker } from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
import type { FeatureCollection, Feature, Geometry } from 'geojson'
import { Menu, PanelLeftClose, MapPin, Search, ArrowDownUp, Footprints, Clock3, ShieldCheck, Route, Layers3, X, Info, Navigation, AlertCircle, LoaderCircle, ChevronRight } from 'lucide-vue-next'

type Point = { lat: number; lon: number; name: string }
type Place = { id: string; name: string; address: string; road_address: string | null; lat: number; lon: number; in_service_area: boolean }
type Path = { coords: [number, number][]; length_m: number; risk_exposure: number; duration_min: number }
type RouteResult = { baseline: Path; risk_weighted: Path; risk_reduction_rate: number | null; extra_distance_m: number; same_route: boolean; notice: string }
type AccidentProps = { severity?: number; year?: number | string; accident_type?: string }
const mapEl = ref<HTMLElement | null>(null)
const sidebarOpen = ref(window.innerWidth > 760)
const activeField = ref<'origin' | 'destination'>('origin')
const origin = ref<Point | null>(null), destination = ref<Point | null>(null)
const queries = ref({ origin: '', destination: '' })
const results = ref<Place[]>([]), searchOpen = ref(false), searching = ref(false)
const status = ref<'idle' | 'loading' | 'baseline' | 'risk' | 'done'>('idle')
const error = ref(''), route = ref<RouteResult | null>(null)
const showAccidents = ref(true), showBaseline = ref(true), selectedAccident = ref<AccidentProps | null>(null)
const limitations = ref('과거 사고다발지역 데이터를 사용하며 실제 안전을 보장하지 않습니다.')
const attribution = ref(''), infoOpen = ref(false), styleError = ref(false)
let map: MapType | null = null, markers: Partial<Record<'origin' | 'destination', Marker>> = {}
let accidents: FeatureCollection | null = null, searchTimer: ReturnType<typeof setTimeout> | null = null, sequenceTimer: ReturnType<typeof setTimeout> | null = null, requestId = 0
const styleUrl = import.meta.env.VITE_MAP_STYLE_URL || 'https://tiles.openfreemap.org/styles/positron'
const emptyLine = (): FeatureCollection => ({ type: 'FeatureCollection', features: [] })
const line = (coords: [number, number][]): FeatureCollection => ({ type: 'FeatureCollection', features: [{ type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates: coords } }] })
const formatDistance = (meters: number) => meters >= 1000 ? `${(meters / 1000).toFixed(2)} km` : `${Math.round(meters)} m`
const formatTime = (minutes: number) => `${Math.round(minutes)}분`
const fmtReduction = (rate: number) => `${Math.round(rate * 100)}%`
function resizeMap() { window.setTimeout(() => map?.resize(), 260) }
function setSource(id: string, data: FeatureCollection | Feature) { const source = map?.getSource(id) as GeoJSONSource | undefined; source?.setData(data) }
function clearSequence() { if (sequenceTimer) clearTimeout(sequenceTimer); sequenceTimer = null }
function resetRoute() { clearSequence(); requestId++; route.value = null; status.value = 'idle'; error.value = ''; setSource('baseline', emptyLine()); setSource('safe', emptyLine()); setSource('exposure', emptyLine()) }
function updateMarkers() {
  if (!map) return
  for (const key of ['origin', 'destination'] as const) {
    markers[key]?.remove(); markers[key] = undefined
    const point = key === 'origin' ? origin.value : destination.value
    if (!point) continue
    const el = document.createElement('div'); el.className = `point-marker ${key}`; el.innerHTML = key === 'origin' ? '출' : '도'
    markers[key] = new maplibregl.Marker({ element: el, draggable: true }).setLngLat([point.lon, point.lat]).addTo(map)
    markers[key]?.on('dragend', () => { const ll = markers[key]!.getLngLat(); setPoint(key, { lat: ll.lat, lon: ll.lng, name: '지도에서 선택한 위치' }); if (origin.value && destination.value) findRoute() })
  }
}
function setPoint(key: 'origin' | 'destination', point: Point) { if (key === 'origin') origin.value = point; else destination.value = point; queries.value[key] = point.name; searchOpen.value = false; results.value = []; resetRoute(); updateMarkers() }
function choosePlace(place: Place) { if (!place.in_service_area) { error.value = '서비스 범위(동대문구) 밖입니다.'; return } setPoint(activeField.value, { lat: place.lat, lon: place.lon, name: place.name }); if (activeField.value === 'origin' && !destination.value) activeField.value = 'destination'; map?.flyTo({ center: [place.lon, place.lat], zoom: 15, duration: 600 }) }
function swapPoints() { const old = origin.value; origin.value = destination.value; destination.value = old; queries.value.origin = origin.value?.name || ''; queries.value.destination = destination.value?.name || ''; resetRoute(); updateMarkers() }
function onQuery(key: 'origin' | 'destination') {
  activeField.value = key; searchOpen.value = true; error.value = ''
  if (searchTimer) clearTimeout(searchTimer)
  const query = queries.value[key].trim(); results.value = []
  if (!query) { searching.value = false; return }
  searchTimer = setTimeout(async () => {
    searching.value = true
    try { const res = await fetch(`/places/search?query=${encodeURIComponent(query)}`); if (!res.ok) throw new Error('검색 서비스를 사용할 수 없습니다.'); const data = await res.json(); if (queries.value[key].trim() === query) results.value = data.results || [] }
    catch { if (queries.value[key].trim() === query) error.value = '장소 검색에 실패했습니다. 잠시 후 다시 시도해 주세요.' }
    finally { searching.value = false }
  }, 350)
}
function animateLine(id: string, coords: [number, number][], duration = 470) {
  const started = performance.now()
  function frame(now: number) { if (!map || !map.getSource(id)) return; const ratio = Math.min(1, (now - started) / duration); const count = Math.max(2, Math.ceil(coords.length * ratio)); setSource(id, line(coords.slice(0, count))); if (ratio < 1) requestAnimationFrame(frame) }
  if (coords.length > 1) requestAnimationFrame(frame)
}
function fitRoute(result: RouteResult) {
  const all = [...result.baseline.coords, ...result.risk_weighted.coords, ...(origin.value ? [[origin.value.lon, origin.value.lat] as [number, number]] : []), ...(destination.value ? [[destination.value.lon, destination.value.lat] as [number, number]] : [])]
  if (!map || !all.length) return
  const bounds = all.reduce((b, p) => b.extend(p), new maplibregl.LngLatBounds(all[0], all[0]))
  map.fitBounds(bounds, { padding: { top: 100, bottom: 100, left: 95, right: 110 }, maxZoom: 16.3, duration: 650 })
}
function nearbyAccidents(coords: [number, number][]): FeatureCollection {
  if (!accidents) return emptyLine()
  const features = accidents.features.filter(f => {
    if (f.geometry.type !== 'Point') return false
    const [lon, lat] = f.geometry.coordinates
    return coords.some(([x, y]) => { const dx = (lon - x) * 88000, dy = (lat - y) * 111000; return dx * dx + dy * dy < 80 * 80 })
  })
  return { type: 'FeatureCollection', features }
}
async function findRoute() {
  if (!origin.value || !destination.value) { error.value = '출발지와 목적지를 먼저 선택해 주세요.'; return }
  resetRoute(); const id = ++requestId; status.value = 'loading'
  try {
    const res = await fetch('/route', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ origin: { lat: origin.value.lat, lon: origin.value.lon }, destination: { lat: destination.value.lat, lon: destination.value.lon } }) })
    if (!res.ok) { let detail = ''; try { detail = (await res.json()).detail || '' } catch {} throw new Error(res.status === 400 ? '출발지 또는 목적지가 서비스 범위 밖입니다.' : res.status === 404 ? '두 지점 사이에 보행 경로가 없습니다.' : detail || '경로를 불러오지 못했습니다.') }
    const data: RouteResult = await res.json(); if (id !== requestId) return
    route.value = data; status.value = 'baseline'; fitRoute(data); animateLine('baseline', data.baseline.coords)
    setSource('exposure', nearbyAccidents(data.baseline.coords))
    sequenceTimer = setTimeout(() => { if (id !== requestId) return; status.value = 'risk'; animateLine('safe', data.risk_weighted.coords); sequenceTimer = setTimeout(() => { if (id === requestId) status.value = 'done' }, 500) }, 650)
  } catch (e) { if (id === requestId) { error.value = e instanceof Error ? e.message : '경로 탐색에 실패했습니다.'; status.value = 'idle' } }
}
async function loadData() {
  try { const res = await fetch('/accidents'); if (res.ok) { accidents = await res.json(); setSource('accidents', accidents!); if (route.value) setSource('exposure', nearbyAccidents(route.value.baseline.coords)) } } catch {}
  try { const res = await fetch('/service-area'); if (res.ok) { const area = await res.json(); setSource('service-area', area); attribution.value = area.properties?.attribution || '' } } catch {}
  try { const res = await fetch('/network/info'); if (res.ok) { const info = await res.json(); if (info.limitations) limitations.value = info.limitations } } catch {}
}
function addLayers() {
  if (!map) return
  for (const layer of map.getStyle().layers) {
    if (layer.type === 'symbol' && layer.layout?.['text-field'] && !layer.id.includes('shield')) {
      map.setLayoutProperty(layer.id, 'text-field', ['coalesce', ['get', 'name:ko'], ['get', 'name:nonlatin'], ['get', 'name'], ['get', 'name:latin']])
    }
  }
  map.addSource('service-area', { type: 'geojson', data: emptyLine() }); map.addLayer({ id: 'service-area-line', type: 'line', source: 'service-area', paint: { 'line-color': '#178564', 'line-width': 1.5, 'line-opacity': .65, 'line-dasharray': [4, 3] } })
  map.addSource('accidents', { type: 'geojson', data: emptyLine() }); map.addSource('exposure', { type: 'geojson', data: emptyLine() })
  map.addLayer({ id: 'accident-circles', type: 'circle', source: 'accidents', paint: { 'circle-radius': ['interpolate', ['linear'], ['zoom'], 10, ['interpolate', ['linear'], ['coalesce', ['to-number', ['get', 'severity']], 1], 1, 2, 20, 5], 14, ['interpolate', ['linear'], ['coalesce', ['to-number', ['get', 'severity']], 1], 1, 3, 20, 8], 17, ['interpolate', ['linear'], ['coalesce', ['to-number', ['get', 'severity']], 1], 1, 4, 20, 11]], 'circle-color': '#d65a56', 'circle-opacity': .22, 'circle-stroke-color': '#c6413f', 'circle-stroke-width': 1 } })
  map.addLayer({ id: 'exposure-circles', type: 'circle', source: 'exposure', paint: { 'circle-radius': ['interpolate', ['linear'], ['zoom'], 10, ['interpolate', ['linear'], ['coalesce', ['to-number', ['get', 'severity']], 1], 1, 3, 20, 7], 14, ['interpolate', ['linear'], ['coalesce', ['to-number', ['get', 'severity']], 1], 1, 5, 20, 12], 17, ['interpolate', ['linear'], ['coalesce', ['to-number', ['get', 'severity']], 1], 1, 8, 20, 19]], 'circle-color': '#cf3432', 'circle-opacity': .22, 'circle-stroke-color': '#be3030', 'circle-stroke-width': 2 } })
  map.addSource('baseline', { type: 'geojson', data: emptyLine() }); map.addSource('safe', { type: 'geojson', data: emptyLine() })
  map.addLayer({ id: 'baseline-halo', type: 'line', source: 'baseline', paint: { 'line-color': '#ffffff', 'line-width': 7, 'line-opacity': .92 } })
  map.addLayer({ id: 'baseline-line', type: 'line', source: 'baseline', paint: { 'line-color': '#68727b', 'line-width': 4, 'line-opacity': .95 } })
  map.addLayer({ id: 'safe-halo', type: 'line', source: 'safe', paint: { 'line-color': '#ffffff', 'line-width': 10 } })
  map.addLayer({ id: 'safe-line', type: 'line', source: 'safe', paint: { 'line-color': '#087f5b', 'line-width': 6 } })
  map.on('click', 'accident-circles', e => { const p = e.features?.[0]?.properties as AccidentProps | undefined; if (p) selectedAccident.value = p })
  map.on('click', 'exposure-circles', e => { const p = e.features?.[0]?.properties as AccidentProps | undefined; if (p) selectedAccident.value = p })
  map.on('mouseenter', 'accident-circles', () => { if (map) map.getCanvas().style.cursor = 'pointer' })
  map.on('mouseleave', 'accident-circles', () => { if (map) map.getCanvas().style.cursor = '' })
  loadData()
}
watch(sidebarOpen, async () => { await nextTick(); resizeMap() })
watch(showAccidents, value => { for (const id of ['accident-circles', 'exposure-circles']) if (map?.getLayer(id)) map.setLayoutProperty(id, 'visibility', value ? 'visible' : 'none') })
watch(showBaseline, value => { for (const id of ['baseline-halo', 'baseline-line']) if (map?.getLayer(id)) map.setLayoutProperty(id, 'visibility', value ? 'visible' : 'none') })
watch(status, value => { if (!map?.getLayer('baseline-line')) return; const dashed = value === 'risk' || value === 'done'; map.setPaintProperty('baseline-line', 'line-dasharray', dashed ? [2, 2] : [1, 0]); map.setPaintProperty('baseline-line', 'line-color', dashed ? '#82909a' : '#64717a'); map.setPaintProperty('baseline-halo', 'line-opacity', dashed ? .7 : .92) })
onMounted(() => { if (!mapEl.value) return; map = new maplibregl.Map({ container: mapEl.value, style: styleUrl, center: [127.048, 37.577], zoom: 13.3, minZoom: 10, maxZoom: 19, attributionControl: false }); map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'bottom-right'); map.addControl(new maplibregl.AttributionControl({ compact: true }), 'bottom-right'); map.on('load', addLayers); map.on('error', e => { if (e.error?.message?.includes('style')) styleError.value = true }); map.on('click', e => { const features = map?.queryRenderedFeatures(e.point, { layers: ['accident-circles', 'exposure-circles'].filter(id => map?.getLayer(id)) }); if (features?.length) return; setPoint(activeField.value, { lat: e.lngLat.lat, lon: e.lngLat.lng, name: '지도에서 선택한 위치' }); if (activeField.value === 'origin') activeField.value = 'destination' }) })
onUnmounted(() => { clearSequence(); if (searchTimer) clearTimeout(searchTimer); map?.remove() })
</script>

<template>
  <div class="app-shell">
    <header class="topbar">
      <button class="icon-button menu-button" :aria-label="sidebarOpen ? '사이드바 접기' : '사이드바 펼치기'" @click="sidebarOpen = !sidebarOpen"><PanelLeftClose v-if="sidebarOpen" :size="21"/><Menu v-else :size="21"/></button>
      <div class="brand"><span class="brand-mark"><Navigation :size="17" :stroke-width="2.8"/></span><span>SafeRoute<span class="brand-ai"> AI</span></span></div>
      <div class="topbar-divider"></div><div class="region"><MapPin :size="15"/><span>서울 동대문구</span></div>
      <button class="info-button" @click="infoOpen = true"><Info :size="17"/><span>서비스 안내</span></button>
    </header>
    <div class="workspace">
      <aside :class="['sidebar', { collapsed: !sidebarOpen }]" aria-label="경로 탐색">
        <div class="sidebar-inner">
          <div class="intro"><div class="eyebrow">동대문구 보행 경로</div><h1>어디로 걸어가시나요?</h1><p>사고다발지역을 고려한 경로를 찾아보세요.</p></div>
          <div class="search-section">
            <div class="search-stack">
              <div class="field-wrap"><span class="field-dot start"></span><input aria-label="출발지 검색" placeholder="출발지를 검색하세요" v-model="queries.origin" @focus="activeField='origin'; searchOpen=true" @input="onQuery('origin')"/><button v-if="queries.origin" class="field-clear" aria-label="출발지 지우기" @click="queries.origin=''; origin=null; resetRoute(); updateMarkers()"><X :size="15"/></button></div>
              <span class="field-connector"></span>
              <div class="field-wrap"><span class="field-dot end"></span><input aria-label="목적지 검색" placeholder="목적지를 검색하세요" v-model="queries.destination" @focus="activeField='destination'; searchOpen=true" @input="onQuery('destination')"/><button v-if="queries.destination" class="field-clear" aria-label="목적지 지우기" @click="queries.destination=''; destination=null; resetRoute(); updateMarkers()"><X :size="15"/></button></div>
              <button class="swap-button" aria-label="출발지와 목적지 교환" title="출발지와 목적지 교환" @click="swapPoints"><ArrowDownUp :size="17"/></button>
            </div>
            <div v-if="searchOpen && queries[activeField].trim()" class="search-results"><div class="results-heading"><Search :size="14"/> 장소 검색 <button aria-label="검색 결과 닫기" @click="searchOpen=false"><X :size="15"/></button></div><div v-if="searching" class="result-message">검색 중...</div><template v-else-if="results.length"><button v-for="place in results" :key="place.id" class="result-item" @click="choosePlace(place)"><MapPin :size="16"/><span><strong>{{ place.name }}</strong><small>{{ place.road_address || place.address }}</small></span><em v-if="!place.in_service_area">범위 밖</em></button></template><div v-else-if="!error" class="result-message">검색 결과가 없습니다. 조금 더 입력해 보세요.</div></div>
            <p class="map-hint"><MapPin :size="14"/> 지도에서 직접 클릭해 선택할 수도 있습니다.</p>
            <div class="selection-row"><button :class="{ selected: activeField==='origin' }" @click="activeField='origin'">출발지 선택</button><button :class="{ selected: activeField==='destination' }" @click="activeField='destination'">목적지 선택</button></div>
            <button class="route-button" :disabled="status==='loading'" @click="findRoute"><LoaderCircle v-if="status==='loading'" class="spin" :size="18"/><Route v-else :size="18"/><span>{{ status==='loading' ? '경로를 찾는 중...' : '경로 탐색' }}</span><ChevronRight v-if="status!=='loading'" :size="18"/></button>
            <p v-if="error" class="error-message"><AlertCircle :size="16"/>{{ error }}</p>
          </div>
          <div v-if="route" class="route-summary"><div class="section-label">추천 경로 <span v-if="status==='baseline'">기존 경로 확인 중</span><span v-else-if="status==='risk'">위험회피 경로 표시 중</span></div><template v-if="status==='done' || status==='risk'"><div class="primary-stat"><div><small>예상 도보 시간</small><strong>{{ formatTime(route.risk_weighted.duration_min) }}</strong></div><div><small>이동 거리</small><strong>{{ formatDistance(route.risk_weighted.length_m) }}</strong></div></div><div v-if="route.same_route" class="same-route"><ShieldCheck :size="18"/> 이 구간은 추가 위험이 없어 최단경로와 동일합니다.</div><div v-else class="comparison"><div><ShieldCheck :size="17"/><span>위험 노출 감소</span><strong>{{ route.risk_reduction_rate === null ? '산정 불가' : fmtReduction(route.risk_reduction_rate) }}</strong></div><div><Footprints :size="17"/><span>추가 이동 거리</span><strong>+{{ formatDistance(route.extra_distance_m) }}</strong></div></div><p class="notice">{{ route.notice }}</p></template></div>
          <div v-if="selectedAccident" class="accident-detail"><div class="section-label">사고다발지역 정보<button aria-label="상세정보 닫기" @click="selectedAccident=null"><X :size="15"/></button></div><div class="detail-row"><span>사고 유형</span><strong>{{ selectedAccident.accident_type || '정보 없음' }}</strong></div><div class="detail-row"><span>조사 연도</span><strong>{{ selectedAccident.year || '정보 없음' }}</strong></div><div class="detail-row"><span>위험도</span><strong>{{ selectedAccident.severity ?? '정보 없음' }}</strong></div></div>
          <div class="options"><div class="section-label"><Layers3 :size="16"/> 지도 표시</div><label class="option-row"><span><i class="legend-dot accident"></i>사고다발지역</span><input type="checkbox" v-model="showAccidents" role="switch"/></label><label class="option-row"><span><i class="legend-line baseline"></i>기존 최단경로</span><input type="checkbox" v-model="showBaseline" role="switch"/></label></div>
          <div class="sidebar-bottom"><button @click="infoOpen=true"><Info :size="15"/> 데이터 및 서비스 안내 <ChevronRight :size="15"/></button></div>
        </div>
      </aside>
      <main class="map-area" aria-label="동대문구 지도"><div ref="mapEl" class="map-canvas"></div><div class="map-top-note"><span class="live-dot"></span> 동대문구 보행 경로 안내</div><div class="map-selection-tip" v-if="!origin || !destination"><MapPin :size="16"/> 지도를 클릭해 {{ activeField==='origin' ? '출발지' : '목적지' }}를 선택하세요</div><div v-if="styleError" class="map-error">지도 타일을 불러오지 못했습니다.</div><div v-if="attribution" class="boundary-attribution">{{ attribution }}</div></main>
    </div>
    <div v-if="infoOpen" class="modal-scrim" @click.self="infoOpen=false"><section class="info-modal" role="dialog" aria-modal="true" aria-label="서비스 안내"><button class="modal-close" aria-label="닫기" @click="infoOpen=false"><X :size="20"/></button><div class="eyebrow">SafeRoute AI</div><h2>서비스 안내</h2><p>동대문구 보행 도로망과 과거 사고다발지역 자료를 바탕으로 위험 노출을 고려한 경로를 추천합니다.</p><h3>데이터의 한계</h3><p>{{ limitations }}</p><h3>지도 범위</h3><p>서울특별시 동대문구를 대상으로 합니다. 출발지와 목적지가 서비스 범위 밖이면 경로를 탐색할 수 없습니다.</p><p v-if="attribution" class="attribution-text">{{ attribution }}</p></section></div>
  </div>
</template>
