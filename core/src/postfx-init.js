// PostFX bootstrap shared by every garden.
// Canonical copy lives in core/src/ — edit there and run `python scripts/sync_core.py`.
import fxConfig from './fx-config.json'
import {createPostFX, getPostFXUrlOverrides} from './postfx.js'

let postFXInitializing = false

const initPostFX = () => {
  const world = window.ecs?.application?.getWorld?.()
  if (!world || window.FX || postFXInitializing) {
    return Boolean(world)
  }

  postFXInitializing = true

  const urlOverrides = getPostFXUrlOverrides()

  try {
    const fx = createPostFX(world, {
      ...fxConfig,
      ...urlOverrides,
      pixelate: {
        ...fxConfig.pixelate,
        ...urlOverrides.pixelate,
      },
      bloom: {
        ...fxConfig.bloom,
        ...urlOverrides.bloom,
      },
      toneMap: {
        ...fxConfig.toneMap,
        ...urlOverrides.toneMap,
      },
    })

    window.FX = fx
    console.info('[Garden] PostFX ready. Use window.FX.getConfig() or window.FX.applyConfig({...}).')
  } catch (error) {
    console.warn('[Garden] PostFX unavailable; using the direct renderer.', error)
  }

  return true
}

// Attach to the ECS init event and poll until the world exists.
export const setupPostFX = () => {
  window.addEventListener('ecsInit', initPostFX)
  const poll = window.setInterval(() => {
    if (initPostFX()) {
      window.clearInterval(poll)
    }
  }, 50)
}
