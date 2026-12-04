import { useEffect, useState } from 'react'
import './App.css'

type Device = {
  device_id: string
  name: string
  device_type: 'router' | 'switch' | 'server'
  ip_address: string
  status: 'online' | 'offline'
}

function isDevice(value: unknown): value is Device {
  return (
    typeof value === 'object' &&
    value !== null &&
    'device_id' in value &&
    typeof value.device_id === 'string' &&
    'name' in value &&
    typeof value.name === 'string' &&
    'device_type' in value &&
    (value.device_type === 'router' ||
      value.device_type === 'switch' ||
      value.device_type === 'server') &&
    'ip_address' in value &&
    typeof value.ip_address === 'string' &&
    'status' in value &&
    (value.status === 'online' || value.status === 'offline')
  )
}

async function fetchDevices(signal: AbortSignal): Promise<Device[]> {
  const response = await fetch('/devices', { signal })
  if (!response.ok) {
    throw new Error(`The API returned HTTP ${response.status}.`)
  }

  const payload: unknown = await response.json()
  if (!Array.isArray(payload)) {
    throw new Error('The API returned an invalid device list.')
  }

  const devices = payload.filter(isDevice)
  if (devices.length !== payload.length) {
    throw new Error('The API returned an invalid device record.')
  }
  return devices
}

function App() {
  const [devices, setDevices] = useState<Device[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    const controller = new AbortController()

    void fetchDevices(controller.signal)
      .then(setDevices)
      .catch((cause: unknown) => {
        if (!controller.signal.aborted) {
          setDevices([])
          setError(
            cause instanceof Error
              ? cause.message
              : 'Unable to load the device inventory.',
          )
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setIsLoading(false)
        }
      })

    return () => controller.abort()
  }, [reloadKey])

  const onlineCount = devices.filter((device) => device.status === 'online').length
  const offlineCount = devices.filter(
    (device) => device.status === 'offline',
  ).length

  return (
    <main className="dashboard">
      <header className="page-header">
        <div className="brand-mark" aria-hidden="true">
          NP
        </div>
        <div className="heading-copy">
          <p className="eyebrow">Network operations</p>
          <h1>NetPulse</h1>
          <p className="subtitle">Live device inventory and status overview</p>
        </div>
        <span className="source-label">
          <span className="source-dot" aria-hidden="true" />
          FastAPI inventory
        </span>
      </header>

      <section aria-labelledby="summary-heading" className="summary-section">
        <div className="section-heading">
          <div>
            <p className="eyebrow">At a glance</p>
            <h2 id="summary-heading">Device summary</h2>
          </div>
        </div>

        <div className="summary-grid">
          <SummaryCard
            label="Total devices"
            value={isLoading || error ? '—' : devices.length}
            className="total-card"
          />
          <SummaryCard
            label="Online devices"
            value={isLoading || error ? '—' : onlineCount}
            className="online-card"
          />
          <SummaryCard
            label="Offline devices"
            value={isLoading || error ? '—' : offlineCount}
            className="offline-card"
          />
        </div>
      </section>

      <section aria-labelledby="inventory-heading" className="inventory-section">
        <div className="inventory-heading">
          <div>
            <p className="eyebrow">Registered hardware</p>
            <h2 id="inventory-heading">Device inventory</h2>
          </div>
          {!isLoading && !error && (
            <span className="record-count">
              {devices.length} {devices.length === 1 ? 'device' : 'devices'}
            </span>
          )}
        </div>

        <div className="table-scroll">
          <table>
            <caption className="visually-hidden">
              Registered devices and their current status
            </caption>
            <thead>
              <tr>
                <th scope="col">Device ID</th>
                <th scope="col">Name</th>
                <th scope="col">Type</th>
                <th scope="col">IP address</th>
                <th scope="col">Status</th>
              </tr>
            </thead>
            <tbody>
              {isLoading ? (
                <tr>
                  <td colSpan={5} className="state-cell" role="status">
                    Loading device inventory…
                  </td>
                </tr>
              ) : error ? (
                <tr>
                  <td colSpan={5} className="state-cell error-cell">
                    <p role="alert">Couldn’t load devices: {error}</p>
                    <button
                      className="retry-button"
                      onClick={() => {
                        setIsLoading(true)
                        setError(null)
                        setReloadKey((key) => key + 1)
                      }}
                      type="button"
                    >
                      Try again
                    </button>
                  </td>
                </tr>
              ) : devices.length === 0 ? (
                <tr>
                  <td colSpan={5} className="state-cell">
                    No devices are registered yet.
                  </td>
                </tr>
              ) : (
                devices.map((device) => (
                  <tr key={device.device_id}>
                    <td className="device-id">{device.device_id}</td>
                    <td className="device-name">{device.name}</td>
                    <td className="device-type">{device.device_type}</td>
                    <td className="device-ip">{device.ip_address}</td>
                    <td>
                      <span className={`status-pill ${device.status}`}>
                        <span className="status-dot" aria-hidden="true" />
                        {device.status}
                      </span>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>

      <footer className="page-footer">
        Inventory is loaded from the NetPulse API and stored in SQLite.
      </footer>
    </main>
  )
}

type SummaryCardProps = {
  label: string
  value: number | string
  className: string
}

function SummaryCard({ label, value, className }: SummaryCardProps) {
  return (
    <article className={`summary-card ${className}`}>
      <p className="summary-label">{label}</p>
      <p className="summary-value" aria-live="polite">
        {value}
      </p>
    </article>
  )
}

export default App
