// Camera-error guard shared by every garden.
// Canonical copy lives in core/src/ — edit there and run `python scripts/sync_core.py`.
//
// The only error UI the 8th Wall landing page used to provide: the browser's
// own permission grant persists per site on HTTPS, so this overlay appears
// only when camera access fails.
export const addCameraErrorGuard = () => {
  XR8.addCameraPipelineModule({
    name: 'garden-camera-guard',
    onCameraStatusChange: ({ status }) => {
      if (status !== 'error' || document.getElementById('garden-camera-error')) return
      const el = document.createElement('div')
      el.id = 'garden-camera-error'
      el.textContent = 'Camera access is needed to see the garden. Allow it in browser site settings, then reload.'
      el.style.cssText = 'position:fixed;left:50%;bottom:24px;transform:translateX(-50%);max-width:92vw;background:rgba(255,255,255,.85);color:#111111;font-family:Arial,Helvetica,sans-serif;font-size:11px;line-height:1.4;padding:6px 12px;border-radius:999px;z-index:9999;text-align:center;'
      document.body.appendChild(el)
    },
  })
}
