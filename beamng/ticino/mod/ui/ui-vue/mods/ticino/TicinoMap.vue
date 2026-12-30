<template>
  <div class="tmap" ref="rootEl" tabindex="-1" @keydown.stop="onKey">
    <div class="view" ref="viewEl" @mousedown="onDown" @wheel.prevent="onWheel" @dblclick.prevent="zoomAt($event, 2)">
      <!-- coarser tiles under everything: no holes while the finer ones load, or where there are none -->
      <img v-for="t in underTiles" :key="'u' + t.key" class="tile" :src="t.src" draggable="false"
           :style="{ left: t.left + 'px', top: t.top + 'px', width: t.size + 1 + 'px', height: t.size + 1 + 'px' }" />
      <img v-for="t in tiles.list" :key="t.key" class="tile" :src="t.src" draggable="false"
           :style="{ left: t.left + 'px', top: t.top + 'px', width: t.size + 1 + 'px', height: t.size + 1 + 'px' }" />
      <!-- the hill climbs and rally stages (races.py): points in metres, the group brings them to the screen -->
      <svg v-if="showRaces" class="lines" :width="w" :height="h">
        <g v-for="r in raceLines" :key="r.name" :transform="lineTransform" :class="{ dim: active && active.name !== r.name }">
          <polyline class="case" :points="r.pts" />
          <polyline :class="['line', r.kind, { hot: active && active.name === r.name }]" :points="r.pts" />
          <polyline class="grab" :points="r.pts" @mousedown.stop @click.stop="select(r)" @mouseenter="hover = r.name"
                    @mouseleave="hover = null" />
        </g>
      </svg>
      <!-- the drive past the sights (spots.py): no clock -->
      <svg v-if="showSights && tour" class="lines" :width="w" :height="h">
        <g :transform="lineTransform" :class="{ dim: active }">
          <polyline class="case" :points="tourPts" />
          <polyline :class="['line', 'tour', { hot: tourOpen }]" :points="tourPts" />
          <polyline class="grab" :points="tourPts" @mousedown.stop @click.stop="selectTour" />
        </g>
      </svg>
      <template v-if="tourOpen && showSights">
        <div v-for="(p, i) in tourStops" :key="'t' + i" class="stop" :style="{ left: p.sx + 'px', top: p.sy + 'px' }">{{ i + 1 }}</div>
      </template>
      <div v-for="l in marks.waters" :key="'w' + l.label" class="water" :style="{ left: l.sx + 'px', top: l.sy + 'px' }">{{ l.label }}</div>
      <!-- the places (spawn points by name): a click takes the car there -->
      <div v-for="p in marks.places" :key="p.name" class="place" :class="['rank' + p.rank, { hot: hover === p.name, left: p.left }]"
           :style="{ left: p.sx + 'px', top: p.sy + 'px' }"
           @mousedown.stop @click.stop="go(p)" @mouseenter="hover = p.name" @mouseleave="hover = null">
        <div class="dot"></div>
        <div class="label" :style="p.dy ? { marginTop: p.dy + 'px' } : null">{{ p.label }}</div>
      </div>
      <!-- the sights made by hand: a click shows the place, its button takes the car there -->
      <div v-for="p in marks.sights" :key="'s' + p.key" class="flag sight" :class="{ hot: hotSight === p.key, small: view.mpp > 60 }"
           :style="{ left: p.sx + 'px', top: p.sy + 'px' }"
           @mousedown.stop @click.stop="pickSight(p)" @mouseenter="hoverSight = p.key" @mouseleave="hoverSight = null">
        <svg class="pin" viewBox="0 0 28 36" :style="{ '--k': pin }">
          <path class="drop" d="M14 1C6.800 1 1 6.800 1 14c0 9 13 21 13 21s13-12 13-21C27 6.800 21.200 1 14 1z" />
          <path class="sign" d="M14 5.500l2.500 5.300 5.800.700-4.300 4 1.100 5.700L14 18.400l-5.100 2.800 1.100-5.700-4.300-4 5.800-.700z" />
        </svg>
        <div class="label" v-if="p.named">{{ p.label }}</div>
      </div>
      <!-- the starts of the races: a click takes the car there -->
      <div v-for="r in marks.races" :key="'r' + r.name" class="flag" :class="[r.kind, { hot: active && active.name === r.name }]"
           :style="{ left: r.sx + 'px', top: r.sy + 'px' }"
           @mousedown.stop @click.stop="go(r)" @mouseenter="hover = r.name" @mouseleave="hover = null">
        <svg class="pin" viewBox="0 0 28 36" :style="{ '--k': pin }">
          <path class="drop" d="M14 1C6.8 1 1 6.8 1 14c0 9 13 21 13 21s13-12 13-21C27 6.800 21.200 1 14 1z" />
          <path v-if="r.kind === 'climb'" class="sign" d="M6 19l5.500-9 3.200 5 1.800-2.600L22 19z" />
          <path v-else class="sign" d="M9 7h11l-2.500 3.700L20 14.500h-9.200V21H9z" />
        </svg>
        <div class="label" v-if="r.named">{{ r.label }}</div>
      </div>
      <!-- a point touched anywhere on the map: the nearest road, where the car can go -->
      <template v-if="spotScreen">
        <svg v-if="spotScreen.far" class="lines" :width="w" :height="h">
          <line class="reach" :x1="spotScreen.tx" :y1="spotScreen.ty" :x2="spotScreen.x" :y2="spotScreen.y" />
        </svg>
        <div class="here" :style="{ left: spotScreen.x + 'px', top: spotScreen.y + 'px' }">
          <div class="ring"></div>
          <button class="start" :class="{ below: spotScreen.y < 90 }" @mousedown.stop @dblclick.stop @click.stop="goHere">
            Take the car here<small v-if="spotScreen.far">the nearest road, {{ spotScreen.far }} away</small>
          </button>
        </div>
      </template>
      <div v-if="finish" class="finish" :style="{ left: finish.x + 'px', top: finish.y + 'px' }"></div>
      <!-- the other players of a BeamMP session: a click takes the car beside theirs -->
      <div v-for="p in playerMarks" :key="'pl' + p.pid" class="player" :class="{ hot: hoverPlayer === p.pid }"
           :style="{ left: p.sx + 'px', top: p.sy + 'px' }"
           @mousedown.stop @click.stop="goPlayer(p)" @mouseenter="hoverPlayer = p.pid" @mouseleave="hoverPlayer = null">
        <svg class="arrow" viewBox="0 0 24 24" :style="{ transform: 'rotate(' + (p.h || 0) + 'deg)' }">
          <path v-if="p.h !== undefined && p.h !== null" d="M12 1.500L20.500 22 12 17.500 3.500 22z" />
          <circle v-else cx="12" cy="12" r="7" />
        </svg>
        <div class="label">{{ p.name }}</div>
      </div>
      <!-- the car -->
      <div v-if="carScreen" class="car" :style="{ left: carScreen.x + 'px', top: carScreen.y + 'px' }">
        <div class="halo"></div>
        <svg class="arrow" viewBox="0 0 24 24" :style="{ transform: 'rotate(' + carScreen.h + 'deg)' }">
          <path d="M12 1.500L20.500 22 12 17.500 3.500 22z" />
        </svg>
      </div>
    </div>

    <!-- the panel: races and places -->
    <div class="side">
      <div class="head">
        <div class="title">Ticino</div>
        <button class="btn" @click="close" title="Close (M / Esc)">&times;</button>
      </div>
      <input class="search" v-model="query" placeholder="Search a place or a race..."
             @focus="typing(true)" @blur="typing(false)" @keydown.enter.stop.prevent="goFirst" />
      <div v-if="!query" class="tabs">
        <button :class="{ on: tab === 'sights' }" @click="tab = 'sights'">Sights <b>{{ sights.length }}</b></button>
        <button :class="{ on: tab === 'races' }" @click="tab = 'races'">Races <b>{{ races.length }}</b></button>
        <button :class="{ on: tab === 'places' }" @click="tab = 'places'">Places <b>{{ places.length }}</b></button>
      </div>
      <div v-if="players.length && !query" class="online">
        <div class="group"><span class="chip mate"></span>Players online</div>
        <div v-for="p in players" :key="'lp' + p.pid" class="race" :class="{ hot: hoverPlayer === p.pid }" title="Show the player"
             @click="showPlayer(p)" @mouseenter="hoverPlayer = p.pid" @mouseleave="hoverPlayer = null">
          <div class="rtext"><div class="rname">{{ p.name }}</div></div>
          <button class="gobtn" title="Take the car beside theirs" @click.stop="goPlayer(p)">Go</button>
        </div>
      </div>
      <div class="list">
        <template v-if="(query && foundSights.length) || (!query && tab === 'sights')">
          <div v-if="tour && !query" class="drive" :class="{ hot: tourOpen }" title="Show the drive" @click="selectTour">
            <div class="rtext">
              <div class="rname">Drive: {{ tour.label }}</div>
              <div class="rinfo">{{ (tour.length_m / 1000).toFixed(0) }} km &middot; about {{ tourMinutes }} min &middot; no clock</div>
            </div>
            <button class="gobtn" @click.stop="toggleTour">{{ tourOn ? "Stop" : "Start" }}</button>
          </div>
          <div class="group"><span class="chip sight"></span>Places made by hand</div>
          <div v-for="p in foundSights" :key="'ls' + p.key" class="race" :class="{ hot: hotSight === p.key }"
               title="Show the place" @click="selectSight(p)" @mouseenter="hoverSight = p.key" @mouseleave="hoverSight = null">
            <div class="rtext"><div class="rname">{{ p.label }}</div></div>
            <button v-if="p.name" class="gobtn" title="Take the car there" @click.stop="go(p)">Go</button>
            <span v-else class="rinfo">no road</span>
          </div>
        </template>
        <template v-if="query || tab === 'races'">
          <template v-for="g in raceGroups" :key="g.kind">
            <div class="group"><span class="chip" :class="g.kind"></span>{{ g.title }}</div>
            <div v-for="r in g.list" :key="'l' + r.name" class="race" :class="{ hot: active && active.name === r.name }"
                 title="Show the route" @click="select(r)" @mouseenter="hover = r.name" @mouseleave="hover = null">
              <div class="rtext">
                <div class="rname">{{ r.label }}</div>
                <div class="rinfo">{{ km(r) }} km &middot; {{ r.climb_m }} m up</div>
              </div>
              <button class="gobtn" title="Take the car to the start" @click.stop="go(r)">Go</button>
            </div>
          </template>
        </template>
        <template v-if="query || tab === 'places'">
          <div v-if="query && found.length" class="group">Places</div>
          <div v-for="p in found" :key="'f' + p.name" class="race" :class="{ hot: hover === p.name }"
               title="Take the car there" @click="go(p)" @mouseenter="hover = p.name" @mouseleave="hover = null">
            <div class="rtext"><div class="rname">{{ p.label }}</div></div>
          </div>
        </template>
        <div v-if="query && !found.length && !raceGroups.length && !foundSights.length" class="none">Nothing found</div>
      </div>
      <div class="toggles">
        <label class="toggle"><input type="checkbox" v-model="showSights" /> Sights on the map</label>
        <label class="toggle"><input type="checkbox" v-model="showRaces" /> Races</label>
      </div>
    </div>

    <!-- the race under the mouse, or the one picked -->
    <div v-if="active" class="card" :class="active.kind">
      <div class="kind">{{ active.kind === 'climb' ? 'Hill climb' : 'Rally stage' }}</div>
      <div class="cname">{{ active.label }}</div>
      <div class="facts">
        <div><b>{{ km(active) }}</b> km</div>
        <div><b>{{ active.climb_m }}</b> m up</div>
        <div v-if="active.laps > 1"><b>{{ active.laps }}</b> laps</div>
        <div v-if="active.gold_s"><b>{{ clock(active.gold_s) }}</b> gold</div>
      </div>
      <svg v-if="profile" class="profile" viewBox="0 0 300 70" preserveAspectRatio="none">
        <polygon :points="profile.area" />
        <polyline :points="profile.line" />
      </svg>
      <div v-if="profile" class="ends"><span>{{ active.from_m }} m</span><span>{{ active.to_m }} m</span></div>
      <button class="start" @click="go(active)">Go to the start</button>
    </div>

    <!-- the sight under the mouse, or the one picked -->
    <div v-else-if="activeSight" class="card sight">
      <img v-if="activeSight.picture" class="picture" :src="'/levels/ticino/' + activeSight.picture" draggable="false" />
      <div class="cname">{{ activeSight.label }}</div>
      <div class="ctext">{{ activeSight.text }}</div>
      <button v-if="activeSight.name" class="start" @click="go(activeSight)">Take the car there</button>
    </div>
    <!-- the drive -->
    <div v-else-if="tourOpen && tour" class="card sight">
      <div class="cname">Drive: {{ tour.label }}</div>
      <div class="facts">
        <div><b>{{ (tour.length_m / 1000).toFixed(0) }}</b> km</div>
        <div>about <b>{{ tourMinutes }}</b> min</div>
      </div>
      <div class="ctext">{{ tour.text }}</div>
      <ol class="stops"><li v-for="p in tour.stops" :key="p.label">{{ p.label }}</li></ol>
      <button class="start" @click="toggleTour">{{ tourOn ? "Stop the drive" : "Start the drive" }}</button>
    </div>

    <div class="tools">
      <button class="btn" @click="zoomBy(2)" title="Zoom in">+</button>
      <button class="btn" @click="zoomBy(0.5)" title="Zoom out">&minus;</button>
      <button class="btn wide" @click="centreCar" title="Centre on the car">Car</button>
      <button class="btn wide" @click="fitAll" title="All of Ticino">All</button>
    </div>
    <div v-if="msg" class="msg">{{ msg }}</div>
    <div class="bottom">
      <span class="scale"><i :style="{ width: scale.px + 'px' }"></i>{{ scale.text }}</span>
      <span>Click anywhere to take the car there; a star is a place made by hand, a flag a race. Drag to move, wheel to zoom, M or Esc to close.</span>
      <span class="credits">{{ info && info.credits }}</span>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick } from "vue"

const ROOT = "/levels/ticino/map/"
const SIDE = 330                               // px of the panel on the left
const rootEl = ref(null), viewEl = ref(null)
const w = ref(1280), h = ref(720)
const info = ref(null)
const view = ref({ x: 0, y: 0, mpp: 100 })     // the world point at the screen's centre, metres a screen pixel
const car = ref(null)
const query = ref("")
const hover = ref(null)
const msg = ref("")
let pollTimer = null, resizeObs = null, drag = null, centred = false

function engineLua(script, cb) {
  if (window.bngApi && window.bngApi.engineLua) window.bngApi.engineLua(script, cb)
}
function typing(on) { engineLua(`if setCEFTyping then setCEFTyping(${on ? "true" : "false"}) end`) }

// ---- the map's geometry
const levels = computed(() => (info.value ? info.value.levels : []))
const have = computed(() => levels.value.map(L => new Set(L.tiles)))
const maxMpp = computed(() => (levels.value.length ? levels.value[levels.value.length - 1].mpp * 2 : 1000))
const minMpp = computed(() => (info.value ? info.value.mpp0 / 2 : 1))

function toScreen(x, y) {
  const v = view.value
  return { x: w.value / 2 + (x - v.x) / v.mpp, y: h.value / 2 - (y - v.y) / v.mpp }
}
function toWorld(sx, sy) {
  const v = view.value
  return { x: v.x + (sx - w.value / 2) * v.mpp, y: v.y - (sy - h.value / 2) * v.mpp }
}

// the tiles of level z on the screen, and the tiles of level z + 1 where z has none
function tilesOf(z, only) {
  const I = info.value, L = levels.value[z]
  if (!I || !L) return { list: [], gaps: [] }
  const size = (I.tile * L.mpp) / view.value.mpp          // screen px of one tile
  const a = toWorld(0, 0), b = toWorld(w.value, h.value)
  const tm = I.tile * L.mpp
  const i0 = Math.max(0, Math.floor((a.x - I.x0) / tm)), i1 = Math.min(L.nx - 1, Math.floor((b.x - I.x0) / tm))
  const j0 = Math.max(0, Math.floor((I.y1 - a.y) / tm)), j1 = Math.min(L.ny - 1, Math.floor((I.y1 - b.y) / tm))
  const out = [], gaps = new Set()
  for (let j = j0; j <= j1; j++) {
    for (let i = i0; i <= i1; i++) {
      const key = `${i}_${j}`
      if (only && !only.has(key)) continue
      if (!have.value[z].has(key)) { gaps.add(`${i >> 1}_${j >> 1}`); continue }
      const s = toScreen(I.x0 + i * tm, I.y1 - j * tm)
      out.push({ key: `${z}/${key}`, src: `${ROOT}${z}/${key}.jpg`, left: Math.floor(s.x), top: Math.floor(s.y), size })
    }
  }
  return { list: out, gaps }
}
// the level whose pixels are the screen's or a little finer
const level = computed(() => {
  const L = levels.value
  if (!L.length) return 0
  let z = 0
  while (z + 1 < L.length && L[z + 1].mpp <= view.value.mpp * 1.2) z++
  return z
})
const tiles = computed(() => tilesOf(level.value))
const underTiles = computed(() => {
  const n = levels.value.length, z = level.value
  if (!n || z >= n - 1) return []
  const out = tilesOf(Math.min(n - 1, z + 3)).list
  return tiles.value.gaps.size ? out.concat(tilesOf(z + 1, tiles.value.gaps).list) : out
})

// ---- places and race starts: a label only where it has room, the towns first, then the races, then the villages
const places = computed(() => (info.value ? info.value.places || [] : []))
const byRank = computed(() => places.value.map(p => ({ ...p, rank: p.rank === undefined ? 1 : p.rank }))
  .sort((a, b) => b.rank - a.rank))
const RANK_MPP = [22, 60, 130, 1e9]            // metres a pixel up to which a place of rank 0, 1, 2, 3 is shown
const RANK_PX = [6.5, 7, 7.8, 9.5]             // about the width of a letter
const pin = computed(() => (view.value.mpp > 60 ? 0.7 : 1))        // the flags are smaller seen from afar
const marks = computed(() => {
  const outP = [], outR = [], outS = [], taken = []
  const free = b => !taken.some(t => b[0] < t[2] && b[2] > t[0] && b[1] < t[3] && b[3] > t[1])
  const onScreen = s => s.x > -60 && s.y > -20 && s.x < w.value + 20 && s.y < h.value + 40
  const starts = (showRaces.value ? races.value : []).map(r => ({ r, s: toScreen(r.x, r.y) })).filter(q => onScreen(q.s))
  for (const { s } of starts) taken.push([s.x - 12 * pin.value, s.y - 34 * pin.value, s.x + 12 * pin.value, s.y])
  const putPlaces = list => {
    for (const p of list) {
      const hot = hover.value === p.name
      if (!hot && view.value.mpp > RANK_MPP[p.rank]) continue
      const s = toScreen(p.x, p.y)
      if (!onScreen(s)) continue
      const len = 16 + p.label.length * RANK_PX[p.rank]
      // a town looks for room on both sides, higher and lower too
      const tries = (p.rank === 3 ? [0, 15, -15] : [0]).flatMap(dy => (p.rank === 3 ? [false, true] : [false]).map(left => ({
        left, dy, box: left ? [s.x - len, s.y + dy - 9, s.x - 6, s.y + dy + 9] : [s.x + 6, s.y + dy - 9, s.x + len, s.y + dy + 9],
      })))
      const at = tries.find(t => free(t.box)) || (hot && tries[0])
      if (!at) continue
      taken.push(at.box, [s.x - 6, s.y - 6, s.x + 6, s.y + 6])
      outP.push({ ...p, sx: s.x, sy: s.y, left: at.left, dy: at.dy })
    }
  }
  // the sights next: every star, its name where there is room
  const stars = (showSights.value ? sights.value : []).map(p => ({ p, s: toScreen(p.x, p.y) })).filter(q => onScreen(q.s))
  for (const { s } of stars) taken.push([s.x - 11 * pin.value, s.y - 33 * pin.value, s.x + 11 * pin.value, s.y])
  putPlaces(byRank.value.filter(p => p.rank === 3))
  for (const { p, s } of stars) {
    const box = [s.x + 14, s.y - 32, s.x + 24 + p.label.length * 7.4, s.y - 10]
    const named = hotSight.value === p.key || (view.value.mpp < 90 && free(box))
    if (named) taken.push(box)
    outS.push({ ...p, sx: s.x, sy: s.y, named })
  }
  for (const { r, s } of starts) {
    const box = [s.x + 14, s.y - 32, s.x + 24 + r.label.length * 7.4, s.y - 10]
    const named = (active.value && active.value.name === r.name) || (view.value.mpp < 90 && free(box))
    if (named) taken.push(box)
    outR.push({ ...r, sx: s.x, sy: s.y, named })
  }
  putPlaces(byRank.value.filter(p => p.rank < 3))
  const outW = []
  for (const l of (info.value && info.value.waters) || []) {
    const s = toScreen(l.x, l.y), half = l.label.length * 4.8
    if (view.value.mpp <= l.mpp && free([s.x - half, s.y - 9, s.x + half, s.y + 9])) outW.push({ ...l, sx: s.x, sy: s.y })
  }
  return { places: outP, races: outR, sights: outS, waters: outW }
})
// ---- the sights made by hand and the drive past some of them (spots.py)
const showSights = ref(true)
const hoverSight = ref(null), pickedSight = ref(null)
const tourOpen = ref(false), tourOn = ref(false)
const sights = computed(() => ((info.value && info.value.sights) || []).map(p => ({ ...p, key: p.name || p.id })))
const hotSight = computed(() => hoverSight.value || pickedSight.value)
const activeSight = computed(() => sights.value.find(p => p.key === hotSight.value) || null)
const foundSights = computed(() => {
  const q = norm(query.value.trim())
  return sights.value.filter(p => !q || norm(p.label).includes(q))
})
const tour = computed(() => (info.value && info.value.tour) || null)
const tourMinutes = computed(() => (tour.value ? Math.round(tour.value.minutes) : 0))
const tourPts = computed(() => (tour.value ? tour.value.line.map(p => p[0] + "," + p[1]).join(" ") : ""))
const tourStops = computed(() => (tour.value ? tour.value.stops : []).map(p => {
  const s = toScreen(p.x, p.y)
  return { sx: s.x, sy: s.y }
}))
function pickSight(p) {
  picked.value = null
  pickedSight.value = p.key
}
function selectSight(p) {
  pickSight(p)
  tourOpen.value = false
  showSights.value = true
  const mpp = Math.min(view.value.mpp, 12)
  view.value = clampView({ x: p.x - (SIDE / 2 - 130) * mpp, y: p.y, mpp })
}
function selectTour() {
  picked.value = pickedSight.value = null
  showSights.value = tourOpen.value = true
  viewLine(tour.value.line)
}
function toggleTour() {
  const on = !tourOn.value
  if (on) msg.value = "Travelling to the start of the drive..."
  engineLua(`ticino_worldmap and ticino_worldmap.uiTour(${on}) or nil`, r => {
    if (!r || !r.ok) msg.value = (r && r.error) || "Failed"
    else tourOn.value = on
  })
}
// ---- the hill climbs and rally stages
const races = computed(() => (info.value ? info.value.races || [] : []))
const showRaces = ref(true)
const tab = ref("sights")
const picked = ref(null)
const active = computed(() => races.value.find(r => r.name === hover.value) ||
  races.value.find(r => r.name === picked.value) || null)
const raceGroups = computed(() => {
  const q = norm(query.value.trim())
  const list = races.value.filter(r => !q || norm(r.label).includes(q))
  return [
    { kind: "malcantone", title: "Malcantone", list: list.filter(r => r.malcantone) },
    { kind: "climb", title: "Hill climbs", list: list.filter(r => !r.malcantone && r.kind === "climb") },
    { kind: "rally", title: "Rally stages", list: list.filter(r => !r.malcantone && r.kind === "rally") },
  ].filter(g => g.list.length)
})
const raceLines = computed(() => races.value.map(r => ({
  name: r.name, kind: r.kind, line: r.line, pts: r.line.map(p => p[0] + "," + p[1]).join(" "),
})))
const lineTransform = computed(() => {
  const k = 1 / view.value.mpp, o = toScreen(0, 0)
  return `matrix(${k} 0 0 ${-k} ${o.x} ${o.y})`
})
const finish = computed(() => {
  const r = active.value
  if (!r || !showRaces.value) return null
  const e = r.line[r.line.length - 1]
  return Math.hypot(e[0] - r.x, e[1] - r.y) > 60 ? toScreen(e[0], e[1]) : null
})
const profile = computed(() => {
  const z = active.value && active.value.profile
  if (!z || z.length < 2) return null
  const lo = Math.min(...z), span = Math.max(Math.max(...z) - lo, 60)
  const line = z.map((v, i) => `${((i * 300) / (z.length - 1)).toFixed(1)},${(66 - ((v - lo) / span) * 60).toFixed(1)}`).join(" ")
  return { line, area: `0,70 ${line} 300,70` }
})
function km(r) { return (r.length_m / 1000).toFixed(1) }
function clock(s) { return Math.floor(s / 60) + ":" + String(Math.round(s % 60)).padStart(2, "0") }
// the whole route in view, beside the panel
function select(r) {
  const race = races.value.find(q => q.name === r.name)
  viewLine(race.line)
  pickedSight.value = null
  tourOpen.value = false
  picked.value = race.name
  showRaces.value = true
}
function viewLine(line) {
  const xs = line.map(p => p[0]), ys = line.map(p => p[1])
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys)
  const mpp = Math.max((x1 - x0) / Math.max(w.value - SIDE - 380, 200), (y1 - y0) / Math.max(h.value - 200, 200), 3)
  view.value = clampView({ x: (x0 + x1) / 2 - (SIDE / 2 - 130) * mpp, y: (y0 + y1) / 2, mpp })
}

function norm(s) { return s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase() }
const found = computed(() => {
  const q = norm(query.value.trim())
  return q ? places.value.filter(p => norm(p.label).includes(q)).slice(0, 30) : places.value
})

const carScreen = computed(() => {
  if (!car.value) return null
  const s = toScreen(car.value.x, car.value.y)
  return { x: s.x, y: s.y, h: car.value.h }
})

// ---- the other players (BeamMP)
const players = ref([])
const hoverPlayer = ref(null)
const playerMarks = computed(() => players.value.map(p => {
  const s = toScreen(p.x, p.y)
  return { ...p, sx: s.x, sy: s.y }
}))
function showPlayer(p) {
  const mpp = Math.min(view.value.mpp, 12)
  view.value = clampView({ x: p.x - (SIDE / 2) * mpp, y: p.y, mpp })
}
function goPlayer(p) {
  msg.value = "Travelling to " + p.name + "..."
  engineLua(`ticino_worldmap and ticino_worldmap.uiGoPlayer(${JSON.stringify(String(p.pid))}) or nil`, r => {
    if (!r || !r.ok) msg.value = (r && r.error) || "Failed"
  })
}

const scale = computed(() => {
  const max = view.value.mpp * 130
  const e = Math.pow(10, Math.floor(Math.log10(max)))
  const m = [5, 2, 1].map(k => k * e).find(v => v <= max) || e
  return { px: m / view.value.mpp, text: m >= 1000 ? m / 1000 + " km" : m + " m" }
})

// ---- moving
function clampView(v) {
  const I = info.value
  if (!I) return v
  const mpp = Math.min(maxMpp.value, Math.max(minMpp.value, v.mpp))
  const x = Math.min(I.x0 + I.width_m, Math.max(I.x0, v.x))
  const y = Math.min(I.y1, Math.max(I.y1 - I.height_m, v.y))
  return { x, y, mpp }
}
function zoomAround(sx, sy, f) {
  const p = toWorld(sx, sy)
  const mpp = view.value.mpp / f
  const v = clampView({ x: p.x - (sx - w.value / 2) * mpp, y: p.y + (sy - h.value / 2) * mpp, mpp })
  view.value = v
}
function zoomAt(e, f) {
  const r = viewEl.value.getBoundingClientRect()
  zoomAround(e.clientX - r.left, e.clientY - r.top, f)
}
function zoomBy(f) { zoomAround((w.value + SIDE) / 2, h.value / 2, f) }
function onWheel(e) { zoomAt(e, e.deltaY < 0 ? 1.25 : 0.8) }
function onDown(e) {
  if (e.button !== 0) return
  spot.value = null
  picked.value = pickedSight.value = null
  tourOpen.value = false
  drag = { x: e.clientX, y: e.clientY, v: { ...view.value } }
  window.addEventListener("mousemove", onMove)
  window.addEventListener("mouseup", onUp)
}
function onMove(e) {
  if (!drag) return
  const v = drag.v
  view.value = clampView({ x: v.x - (e.clientX - drag.x) * v.mpp, y: v.y + (e.clientY - drag.y) * v.mpp, mpp: v.mpp })
}
function onUp(e) {
  if (drag && e && Math.abs(e.clientX - drag.x) + Math.abs(e.clientY - drag.y) < 6) {
    const r = viewEl.value.getBoundingClientRect()
    touch(toWorld(e.clientX - r.left, e.clientY - r.top))
  }
  drag = null
  window.removeEventListener("mousemove", onMove)
  window.removeEventListener("mouseup", onUp)
}
function fitAll() {
  const I = info.value
  if (!I) return
  const mpp = Math.max(I.width_m / (w.value - SIDE), I.height_m / Math.max(h.value - 60, 200)) * 1.02
  view.value = clampView({ x: I.x0 + I.width_m / 2 - (SIDE / 2) * mpp, y: I.y1 - I.height_m / 2 - 16 * mpp, mpp })
}
function centreCar() {
  if (!car.value) return
  picked.value = null
  const mpp = Math.min(view.value.mpp, 12)
  view.value = clampView({ x: car.value.x - (SIDE / 2) * mpp, y: car.value.y, mpp })
}

// ---- actions
function go(p) {
  msg.value = "Travelling to " + p.label + "..."
  engineLua(`ticino_worldmap and ticino_worldmap.uiGo(${JSON.stringify(p.name)}) or nil`, r => {
    if (!r || !r.ok) msg.value = (r && r.error) || "Failed"
  })
}
// a touch on the bare map: the game finds the nearest free lane (landings.lua), the button takes the car there
const spot = ref(null)
let touches = 0
function touch(t) {
  const n = ++touches
  msg.value = ""
  engineLua(`ticino_worldmap and ticino_worldmap.uiNear(${t.x.toFixed(1)}, ${t.y.toFixed(1)}) or nil`, r => {
    if (n !== touches || !r) return
    if (r.ok) spot.value = { x: r.x, y: r.y, d: r.d, tx: t.x, ty: t.y }
    else msg.value = r.error || ""
  })
}
const spotScreen = computed(() => {
  const p = spot.value
  if (!p) return null
  const s = toScreen(p.x, p.y), t = toScreen(p.tx, p.ty)
  const far = p.d < 100 ? "" : p.d < 950 ? Math.round(p.d / 50) * 50 + " m" : (p.d / 1000).toFixed(1) + " km"
  return { x: s.x, y: s.y, tx: t.x, ty: t.y, far }
})
function goHere() {
  const p = spot.value
  if (!p) return
  msg.value = "Travelling there..."
  engineLua(`ticino_worldmap and ticino_worldmap.uiGoTo(${p.x.toFixed(1)}, ${p.y.toFixed(1)}) or nil`, r => {
    if (!r || !r.ok) msg.value = (r && r.error) || "Failed"
  })
}
function goFirst() {
  if (!query.value.trim()) return
  const first = foundSights.value.find(p => p.name)
  if (first) go(first)
  else if (found.value.length) go(found.value[0])
  else if (raceGroups.value.length) go(raceGroups.value[0].list[0])
}
function close() { engineLua("if ticino_worldmap then ticino_worldmap.close() end") }
function onKey(e) {
  if (e.target && e.target.tagName === "INPUT") {
    if (e.key === "Escape") query.value = ""
    return
  }
  if (e.key === "Escape" && spot.value) spot.value = null
  else if (e.key === "Escape" && (picked.value || pickedSight.value || tourOpen.value)) {
    picked.value = pickedSight.value = null
    tourOpen.value = false
  }
  else if (e.key === "Escape" || e.key === "m" || e.key === "M") close()
  else if (e.key === "+") zoomBy(2)
  else if (e.key === "-") zoomBy(0.5)
}

function poll() {
  engineLua("ticino_worldmap and ticino_worldmap.uiState() or nil", s => {
    if (!s) return
    car.value = s.car || null
    tourOn.value = !!s.tour
    players.value = Array.isArray(s.players) ? s.players : Object.values(s.players || {})
    if (!centred && info.value && car.value) {
      centred = true
      // the whole of Ticino first, as the stock map shows the whole level; the car in the middle
      fitAll()
      view.value = clampView({ ...view.value, x: car.value.x - (SIDE / 4) * view.value.mpp, y: car.value.y, mpp: view.value.mpp / 2 })
    }
  })
}

function measure() {
  const el = viewEl.value
  if (!el) return
  w.value = el.clientWidth || 1280
  h.value = el.clientHeight || 720
}

onMounted(() => {
  measure()
  if (window.ResizeObserver) {
    resizeObs = new ResizeObserver(measure)
    resizeObs.observe(viewEl.value)
  }
  engineLua("if ticino_worldmap then ticino_worldmap.uiOpened() end")
  engineLua("ticino_worldmap and ticino_worldmap.uiInfo() or nil", r => {
    if (!r || r.missing) { msg.value = "Map not found in the level (levels/ticino/map)"; return }
    info.value = r
    fitAll()
    poll()
  })
  pollTimer = setInterval(poll, 500)
  nextTick(() => rootEl.value && rootEl.value.focus())
})

onUnmounted(() => {
  clearInterval(pollTimer)
  if (resizeObs) resizeObs.disconnect()
  onUp()
  typing(false)
  engineLua("if ticino_worldmap then ticino_worldmap.uiClosed() end")
})
</script>

<style scoped>
.tmap { --panel: rgba(18, 24, 30, 0.93); --edge: rgba(255, 255, 255, 0.1); --climb: #e5352b; --sight: #d99a00; --tour: #1fa36b; --rally: #1f7fe0;
  --accent: #ff7a1a; position: absolute; inset: 0; background: rgb(24, 31, 38); color: #f4f5f6; font-family: inherit;
  overflow: hidden; outline: none; user-select: none; }
.tmap button { font-family: inherit; }
.view { position: absolute; inset: 0; overflow: hidden; cursor: grab; }
.view:active { cursor: grabbing; }
.tile { position: absolute; pointer-events: none; image-rendering: auto; }
.water { position: absolute; transform: translate(-50%, -50%); pointer-events: none; white-space: nowrap; font-size: 14px;
  font-style: italic; letter-spacing: 2px; color: #e6f3fa; text-shadow: 0 0 4px rgba(20, 60, 90, 0.9); }

.place { position: absolute; transform: translate(-4px, -4px); cursor: pointer; white-space: nowrap; z-index: 2; }
.place .dot { width: 8px; height: 8px; box-sizing: border-box; border-radius: 50%; background: #fff; border: 2px solid #1d2730; }
.place .label { position: absolute; left: 12px; top: -6px; font-size: 13px; line-height: 20px; font-weight: 600;
  color: #16202a; text-shadow: 0 0 2px #fff, 0 0 3px #fff, 0 0 4px #fff, 0 0 6px rgba(255, 255, 255, 0.8); }
.place.rank0 .label { font-size: 12px; font-weight: 500; }
.place.rank2 .label { font-size: 14px; }
.place.rank3 { transform: translate(-5px, -5px); }
.place.rank3 .dot { width: 11px; height: 11px; }
.place.rank3 .label { font-size: 17px; font-weight: 700; left: 15px; }
.place.left .label { left: auto; right: 0; }
.place.hot { z-index: 4; }
.place.hot .dot { background: var(--accent); }
.place.hot .label { color: #fff; background: var(--accent); text-shadow: none; padding: 0 8px; border-radius: 4px; }

.lines { position: absolute; inset: 0; pointer-events: none; z-index: 1; }
.lines polyline { fill: none; stroke-linejoin: round; stroke-linecap: round; vector-effect: non-scaling-stroke; }
.lines .case { stroke: #fff; stroke-width: 8; }
.lines .line { stroke-width: 4.5; }
.lines .line.climb { stroke: var(--climb); }
.lines .line.rally { stroke: var(--rally); }
.lines .line.tour { stroke: var(--tour); }
.lines .line.hot { stroke-width: 6; }
.lines .grab { stroke: transparent; stroke-width: 18; pointer-events: stroke; cursor: pointer; }
.lines .dim .case, .lines .dim .line { opacity: 0.45; }

.flag { position: absolute; cursor: pointer; white-space: nowrap; z-index: 3; }
.flag .pin { position: absolute; left: -14px; top: -35px; width: 28px; height: 36px; filter: drop-shadow(0 2px 2px rgba(0, 0, 0, 0.5));
  transform-origin: 50% 97%; transform: scale(var(--k)); }
.flag .drop { stroke: #fff; stroke-width: 2; }
.flag .sign { fill: #fff; }
.flag.climb .drop { fill: var(--climb); }
.flag.rally .drop { fill: var(--rally); }
.flag .label { position: absolute; left: 15px; top: -32px; padding: 0 7px; font-size: 13px; line-height: 21px; font-weight: 700;
  color: #fff; border-radius: 4px; box-shadow: 0 1px 3px rgba(0, 0, 0, 0.5); }
.flag.climb .label { background: var(--climb); }
.flag.rally .label { background: var(--rally); }
.flag.hot { z-index: 6; }
.flag.hot .pin { transform: scale(1.2); }
.flag.sight { z-index: 3; }
.flag.sight .drop { fill: var(--sight); }
.flag.sight .label { background: #7a5600; }
.flag.sight.hot { z-index: 7; }
.stop { position: absolute; width: 22px; height: 22px; margin: -11px 0 0 -11px; border-radius: 50%; background: var(--tour); color: #fff;
  border: 2px solid #fff; box-sizing: border-box; font-size: 12px; line-height: 18px; font-weight: 700; text-align: center; z-index: 5; pointer-events: none; }
.finish { position: absolute; width: 16px; height: 16px; margin: -10px 0 0 -10px; border-radius: 50%; border: 2px solid #fff; z-index: 3;
  pointer-events: none; box-shadow: 0 0 0 2px #111; background: conic-gradient(#111 25%, #fff 0 50%, #111 0 75%, #fff 0); }

.car { position: absolute; z-index: 5; pointer-events: none; }
.car .halo { position: absolute; left: -21px; top: -21px; width: 42px; height: 42px; border-radius: 50%; background: rgba(255, 122, 26, 0.3);
  border: 2px solid rgba(255, 255, 255, 0.85); box-sizing: border-box; }
.car .arrow { position: absolute; left: -15px; top: -15px; width: 30px; height: 30px; }
.car .arrow path { fill: var(--accent); stroke: #fff; stroke-width: 1.8; stroke-linejoin: round; }

.player { position: absolute; width: 0; height: 0; z-index: 5; cursor: pointer; }
.player .arrow { position: absolute; left: -11px; top: -11px; width: 22px; height: 22px; }
.player .arrow path, .player .arrow circle { fill: #35c4f0; stroke: #fff; stroke-width: 2; stroke-linejoin: round; }
.player .label { position: absolute; left: 14px; top: -10px; padding: 0 7px; font-size: 13px; line-height: 20px; font-weight: 700; white-space: nowrap;
  color: #fff; background: rgba(12, 62, 80, 0.9); border-radius: 4px; }
.player.hot { z-index: 6; }
.player.hot .label { background: #0f7ea3; }
.online { flex: none; max-height: 30%; overflow-y: auto; padding-bottom: 6px; border-bottom: 1px solid var(--edge); }

.side { position: absolute; left: 14px; top: 14px; bottom: 46px; width: 316px; display: flex; flex-direction: column; z-index: 6;
  background: var(--panel); border: 1px solid var(--edge); border-radius: 10px; overflow: hidden; }
.head { display: flex; align-items: center; justify-content: space-between; padding: 12px 12px 8px 16px; }
.title { font-size: 24px; font-weight: 700; }
.search { margin: 0 12px 10px; font: inherit; font-size: 14px; padding: 8px 10px; border-radius: 6px; border: 1px solid rgba(255, 255, 255, 0.2);
  background: rgba(0, 0, 0, 0.35); color: #fff; outline: none; }
.search:focus { border-color: var(--accent); }
.tabs { display: flex; margin: 0 12px 6px; background: rgba(0, 0, 0, 0.35); border-radius: 6px; padding: 3px; }
.tabs button { flex: 1; height: 30px; border: none; border-radius: 4px; background: none; color: #c3cad0; font-size: 14px; cursor: pointer; }
.tabs button b { font-weight: 400; opacity: 0.7; margin-left: 4px; }
.tabs button.on { background: var(--accent); color: #1a1206; font-weight: 700; }
.list { flex: 1; min-height: 0; overflow-y: auto; }
.list::-webkit-scrollbar { width: 8px; }
.list::-webkit-scrollbar-thumb { background: rgba(255, 255, 255, 0.22); border-radius: 4px; }
.group { display: flex; align-items: center; gap: 8px; padding: 10px 16px 4px; font-size: 13px; font-weight: 700; color: #aeb7be; }
.chip { flex: none; width: 10px; height: 10px; border-radius: 50%; }
.chip.climb { background: var(--climb); }
.chip.malcantone { background: var(--accent); }
.chip.rally { background: var(--rally); }
.chip.sight { background: var(--sight); }
.chip.mate { background: #35c4f0; }
.drive { display: flex; align-items: center; gap: 8px; margin: 4px 12px; padding: 8px 10px; border-radius: 6px; cursor: pointer;
  background: rgba(31, 163, 107, 0.28); }
.drive.hot, .drive:hover { background: rgba(31, 163, 107, 0.5); }
.race { display: flex; align-items: center; gap: 8px; padding: 6px 12px 6px 16px; cursor: pointer; }
.race.hot { background: rgba(255, 255, 255, 0.1); }
.rtext { flex: 1; min-width: 0; }
.rname { font-size: 14px; line-height: 18px; }
.rinfo { font-size: 12px; line-height: 16px; color: #aeb7be; }
.gobtn { flex: none; height: 26px; padding: 0 12px; border-radius: 5px; border: 1px solid rgba(255, 255, 255, 0.28); background: none; color: #fff;
  font-size: 13px; font-weight: 700; cursor: pointer; }
.race.hot .gobtn { border-color: var(--accent); }
.gobtn:hover { background: var(--accent); color: #1a1206; }
.none { padding: 14px 16px; font-size: 14px; color: #aeb7be; }
.toggles { display: flex; gap: 18px; padding: 0 16px; border-top: 1px solid var(--edge); }
.toggle { display: flex; align-items: center; gap: 8px; padding: 10px 0; font-size: 13px; cursor: pointer; }
.toggle input { accent-color: var(--accent); margin: 0; }

.card { position: absolute; right: 14px; top: 14px; width: 276px; padding: 14px 16px 16px; box-sizing: border-box; z-index: 6; background: var(--panel);
  border: 1px solid var(--edge); border-radius: 10px; }
.card .kind { font-size: 13px; font-weight: 700; }
.card.climb .kind { color: #ff7d74; }
.card.rally .kind { color: #74b6ff; }
.reach { stroke: #fff; stroke-width: 2; stroke-dasharray: 5 5; opacity: 0.85; }
.here { position: absolute; width: 0; height: 0; z-index: 6; }
.here .ring { position: absolute; left: -9px; top: -9px; width: 18px; height: 18px; box-sizing: border-box; border: 4px solid #ff7a1a; border-radius: 50%;
  background: #fff; box-shadow: 0 0 0 2px rgba(0, 0, 0, 0.45); }
.here .start { position: absolute; height: auto; bottom: 18px; left: 0; width: auto; margin: 0; transform: translateX(-50%); padding: 8px 14px; white-space: nowrap;
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.5); }
.here .start.below { bottom: auto; top: 18px; }
.here small { display: block; font-weight: 400; font-size: 11px; }
.picture { display: block; width: calc(100% + 32px); margin: -14px -16px 12px; border-radius: 9px 9px 0 0; }
.ctext { font-size: 13px; line-height: 18px; color: #c3cad0; }
.facts + .ctext { margin-top: 8px; }
.stops { margin: 10px 0 0; padding-left: 20px; font-size: 13px; line-height: 20px; }
.cname { font-size: 19px; line-height: 24px; font-weight: 700; margin: 2px 0 10px; }
.facts { display: flex; flex-wrap: wrap; gap: 4px 16px; font-size: 13px; color: #c3cad0; }
.facts b { font-size: 16px; color: #fff; }
.profile { display: block; width: 100%; height: 70px; margin-top: 12px; }
.profile polyline { fill: none; stroke-width: 2.5; vector-effect: non-scaling-stroke; stroke-linejoin: round; }
.card.climb .profile polyline { stroke: #ff7d74; }
.card.rally .profile polyline { stroke: #74b6ff; }
.card.climb .profile polygon { fill: rgba(229, 53, 43, 0.35); }
.card.rally .profile polygon { fill: rgba(31, 127, 224, 0.35); }
.ends { display: flex; justify-content: space-between; margin-top: 4px; font-size: 12px; color: #aeb7be; }
.start { width: 100%; height: 38px; margin-top: 12px; border: none; border-radius: 6px; background: var(--accent); color: #1a1206; font-size: 15px;
  font-weight: 700; cursor: pointer; }
.start:hover { background: #ff9447; }

.tools { position: absolute; right: 14px; bottom: 46px; display: flex; flex-direction: column; align-items: flex-end; gap: 6px; z-index: 6; }
.btn { min-width: 36px; height: 34px; font-size: 19px; line-height: 1; border-radius: 6px; border: 1px solid rgba(255, 255, 255, 0.2);
  background: var(--panel); color: #fff; cursor: pointer; }
.btn.wide { font-size: 13px; width: 48px; padding: 0; }
.btn:hover { background: #38444f; }
.msg { position: absolute; top: 18px; left: 50%; transform: translateX(-50%); padding: 10px 18px; background: var(--panel); border-radius: 8px; z-index: 7;
  font-size: 15px; }
.bottom { position: absolute; left: 0; right: 0; bottom: 0; height: 32px; padding: 0 16px; display: flex; align-items: center;
  justify-content: space-between; gap: 24px; font-size: 12px; background: var(--panel); z-index: 6; white-space: nowrap; }
.scale { display: flex; align-items: center; gap: 8px; width: 200px; }
.scale i { height: 5px; border: 2px solid #fff; border-top: none; box-sizing: border-box; }
.credits { color: #aeb7be; overflow: hidden; text-overflow: ellipsis; }
</style>
