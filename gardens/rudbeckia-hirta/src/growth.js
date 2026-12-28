// Staged growth shared by every garden.
// Canonical copy lives in core/src/ — edit there and run `python scripts/sync_core.py`.
//
// Growth is driven by the garden's growth-config.json:
//   mode            "weekly" (calendar-week cycle), "stages" (legacy: time-based
//                   stage swap since planting) or "none"
//   count           number of stage GLBs (weekly: 7 = one per day)
//   window_minutes  stages mode only: minutes per stage
//   asset           stage asset template, "{nn}" = zero-padded stage number
//                   e.g. "assets/gardens/garden_stage_{nn}.glb"
//   planted_key     stages mode only: localStorage key set by the welcome page
//                   ("garden_planted_<slug>")
//
// Weekly mode: no planting date, same stage for every viewer. Monday = sprout
// (stage 1) ... Sunday = full bloom (last stage), then Monday starts over (no
// wilting). Uses the viewer's local day. `?age=N` forces day N of the cycle
// (0 = Monday sprout ... 6 = Sunday bloom) for filming and testing.
import growthConfig from './growth-config.json'

const CFG = growthConfig || {}
const MODE = CFG.mode || 'none'
const WEEKLY = MODE === 'weekly'
const DAYS = 7
const STAGE_COUNT = Number(CFG.count) || 1
const STAGE_WINDOW_MS = (Number(CFG.window_minutes) || 0) * 60 * 1000
const PLANTED_KEY = CFG.planted_key || 'garden_planted'
const ASSET_TEMPLATE = CFG.asset || 'assets/gardens/garden_stage_{nn}.glb'

const stageAsset = (stage) => ASSET_TEMPLATE.replace('{nn}', String(stage).padStart(2, '0'))

const escapeRe = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

const assetRegex = () => {
  const parts = ASSET_TEMPLATE.split('{nn}').map(escapeRe)
  return new RegExp('^' + parts.join('\\d+') + '$')
}

const readPlanted = () => {
  try {
    return Number(window.localStorage.getItem(PLANTED_KEY)) || null
  } catch (e) {
    return null
  }
}

// Day of the cycle, 0 = Monday ... 6 = Sunday. `?age=N` overrides the clock.
const cycleDay = () => {
  try {
    const raw = new URLSearchParams(window.location.search).get('age')
    if (raw !== null && raw.trim() !== '' && Number.isFinite(Number(raw))) {
      return Math.min(DAYS - 1, Math.max(0, Math.round(Number(raw))))
    }
  } catch (e) { /* no window.location — fall through to the clock */ }
  return (new Date().getDay() + 6) % 7
}

const currentStage = () => {
  if (WEEKLY) return 1 + Math.round(cycleDay() * (STAGE_COUNT - 1) / (DAYS - 1))
  const planted = readPlanted()
  if (!planted || !STAGE_WINDOW_MS) return 1
  return Math.min(STAGE_COUNT, 1 + Math.floor((Date.now() - planted) / STAGE_WINDOW_MS))
}

// Runs before ecs.application.init(scene) (the garden's app.js executes before
// the entry body), so mutating the imported scene JSON swaps the garden GLB.
const applyStage = (scene) => {
  const stage = currentStage()
  const wantAsset = stageAsset(stage)
  const re = assetRegex()
  const stageObjects = Object.values(scene.objects || {}).filter((obj) => {
    const asset = obj && obj.gltfModel && obj.gltfModel.src && obj.gltfModel.src.asset
    return typeof asset === 'string' && re.test(asset)
  })
  if (stageObjects.length) {
    // Keep exactly one stage object (the current stage); drop the rest before
    // ecs init so they neither render nor preload their GLBs.
    let kept = stageObjects.find((obj) => obj.gltfModel.src.asset === wantAsset)
    if (!kept) {
      kept = stageObjects[0]
      kept.gltfModel.src.asset = wantAsset
    }
    for (const obj of stageObjects) {
      if (obj !== kept) delete scene.objects[obj.id]
    }
    console.info(`[Garden] growth stage ${stage}/${STAGE_COUNT} (${wantAsset})`)
  } else {
    console.warn(`[Garden] no ${ASSET_TEMPLATE} objects in scene — growth stage not applied`)
  }
  return stage
}

// If the user returns to the tab in a later growth stage, reload into it.
// Gating on visibilitychange means a reload only fires when the tab becomes
// visible again — never mid-session, so the camera pipeline is not restarted
// while AR is running (a restarted feed can come up flipped).
const watchReload = (bootStage) => {
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden && currentStage() !== bootStage) window.location.reload()
  })
}

// Weekly mode: "days until bloom: N" pill, "blooming" on Sunday. Set once: it
// must name the day of the flower on screen, also when midnight passes.
// Gardens without the legacy pill markup (everything except thesunkenblimp)
// get one created here.
const setupWeeklyPill = () => {
  const left = DAYS - 1 - cycleDay()
  const mount = () => {
    let pill = document.getElementById('garden-countdown')
    if (!pill) {
      pill = document.createElement('div')
      pill.id = 'garden-countdown'
      // styled like the site chips (v-e-v.org recipe): 11px/500, 8px radius,
      // hairline border, .5 white + 18px blur
      pill.style.cssText = 'position:fixed;bottom:16px;left:50%;transform:translateX(-50%);z-index:9999;'
        + 'background:rgba(255,255,255,.5);-webkit-backdrop-filter:blur(18px);backdrop-filter:blur(18px);'
        + 'color:#2f2f2f;border:1px solid rgba(33,33,33,.14);border-radius:8px;padding:6px 9px;'
        + 'font-family:Inter,Arial,Helvetica,sans-serif;font-size:11px;font-weight:500;'
        + 'letter-spacing:.02em;line-height:1.3;white-space:nowrap;'
      document.body.appendChild(pill)
    }
    pill.textContent = left === 0 ? 'blooming' : `days until bloom: ${left}`
    pill.style.display = 'block'
  }
  if (document.body) mount()
  else document.addEventListener('DOMContentLoaded', mount)
}

// Info pill: countdown to full bloom (same wording/format as the welcome page).
const setupCountdown = () => {
  const TOTAL_MS = STAGE_WINDOW_MS * STAGE_COUNT
  const infoCountdown = document.getElementById('garden-countdown')
  if (!infoCountdown) return
  const updateCountdown = () => {
    const planted = readPlanted()
    if (!planted) {
      infoCountdown.style.display = 'none'
      return
    }
    const remaining = TOTAL_MS - (Date.now() - planted)
    if (remaining <= 0) {
      infoCountdown.textContent = 'in full bloom.'
    } else if (remaining < 60 * 1000) {
      infoCountdown.textContent = 'full bloom any minute now.'
    } else {
      const mins = Math.max(1, Math.round(remaining / (60 * 1000)))
      const h = Math.floor(mins / 60)
      const m = mins % 60
      infoCountdown.textContent = h === 0
        ? `full bloom in ${m} min.`
        : (m === 0 ? `full bloom in ${h} h.` : `full bloom in ${h} h ${m} min.`)
    }
    infoCountdown.style.display = 'block'
  }
  updateCountdown()
  window.setInterval(updateCountdown, 60 * 1000)
}

export const setupGrowth = (scene) => {
  if (MODE !== 'stages' && !WEEKLY) return
  const bootStage = applyStage(scene)
  watchReload(bootStage)
  if (WEEKLY) setupWeeklyPill()
  else setupCountdown()
}
