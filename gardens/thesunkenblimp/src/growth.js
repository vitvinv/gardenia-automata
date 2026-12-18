// Staged growth shared by every garden.
// Canonical copy lives in core/src/ — edit there and run `python scripts/sync_core.py`.
//
// Growth is driven by the garden's growth-config.json:
//   mode            "stages" (time-based stage swap) or "none"
//   count           number of stage GLBs
//   window_minutes  minutes per stage (full bloom after count * window_minutes)
//   asset           stage asset template, "{nn}" = zero-padded stage number
//                   e.g. "assets/gardens/garden_stage_{nn}.glb"
//   planted_key     localStorage key set by the welcome page
//                   ("garden_planted_<slug>")
import growthConfig from './growth-config.json'

const CFG = growthConfig || {}
const MODE = CFG.mode || 'none'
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

const currentStage = () => {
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
  if (MODE !== 'stages') return
  const bootStage = applyStage(scene)
  watchReload(bootStage)
  setupCountdown()
}
