import scene from './.expanse.json'
import targets from './targets.js'
import {setupPostFX} from './postfx-init.js'
import {setupGrowth} from './growth.js'
import {addCameraErrorGuard} from './camera-guard.js'

// Growth stages run before ECS init (this module executes before the entry
// body), so mutating the imported scene JSON swaps the garden GLB to the
// current stage. Configured in growth-config.json (mode "none" disables it).
setupGrowth(scene)

setupPostFX()

const onxrloaded = () => {
  // Image targets wired into this garden live in ./targets.js — regenerate it
  // with `python scripts/new_garden.py --register-target <slug>`.
  XR8.XrController.configure({
    imageTargetData: targets,
  })
  addCameraErrorGuard()
}

window.XR8 ? onxrloaded() : window.addEventListener('xrloaded', onxrloaded)
