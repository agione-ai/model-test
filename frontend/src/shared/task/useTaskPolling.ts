export function useTaskPolling() {
  let timer: number | null = null
  let running = false

  function stop() {
    if (timer != null) {
      window.clearInterval(timer)
      timer = null
    }
    running = false
  }

  function start(callback: () => Promise<void> | void, interval = 1500) {
    stop()
    timer = window.setInterval(async () => {
      if (running) {
        return
      }
      running = true
      try {
        await callback()
      } finally {
        running = false
      }
    }, interval)
  }

  return {
    start,
    stop
  }
}
