import { useEffect, useRef, useState } from 'react'
import AddDeviceForm from './AddDeviceForm'
import AnalyticsPanel from './AnalyticsPanel'
import { useAuth } from './auth-context'
import LoginPage from './LoginPage'
import {
  listDevices,
  isDeviceStatus,
  isDeviceType,
  updateDeviceStatus,
  type Device,
  type DeviceStatus,
  type DeviceType,
} from './api'
import './App.css'

function App() {
  const { user } = useAuth()
  return user ? <Dashboard /> : <LoginPage />
}

function Dashboard() {
  const { user, signOut } = useAuth()
  const [allDevices, setAllDevices] = useState<Device[]>([])
  const [visibleDevices, setVisibleDevices] = useState<Device[]>([])
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState<DeviceStatus | ''>('')
  const [typeFilter, setTypeFilter] = useState<DeviceType | ''>('')
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)
  const [isFormOpen, setIsFormOpen] = useState(false)
  const [successMessage, setSuccessMessage] = useState<string | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const [updating, setUpdating] = useState<string | null>(null)
  const pendingUpdate = useRef<AbortController | null>(null)

  useEffect(() => () => pendingUpdate.current?.abort(), [])

  useEffect(() => {
    const controller = new AbortController()

    void Promise.all([
      listDevices({}, controller.signal),
      listDevices(
        {
          search,
          status: statusFilter || undefined,
          device_type: typeFilter || undefined,
        },
        controller.signal,
      ),
    ])
      .then(([inventory, filtered]) => {
        setAllDevices(inventory)
        setVisibleDevices(filtered)
        setError(null)
      })
      .catch((cause: unknown) => {
        if (!controller.signal.aborted) {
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
  }, [reloadKey, search, statusFilter, typeFilter])

  const onlineCount = allDevices.filter(
    (device) => device.status === 'online',
  ).length
  const offlineCount = allDevices.filter(
    (device) => device.status === 'offline',
  ).length

  function startLoading() {
    setIsLoading(true)
    setError(null)
    setSuccessMessage(null)
  }

  function retryLoading() {
    startLoading()
    setReloadKey((key) => key + 1)
  }

  function clearFilters() {
    startLoading()
    setSearch('')
    setStatusFilter('')
    setTypeFilter('')
  }

  function handleDeviceAdded(device: Device) {
    setIsFormOpen(false)
    setSuccessMessage(`Device “${device.name}” was added successfully.`)
    setIsLoading(true)
    setError(null)
    setReloadKey((key) => key + 1)
  }

  function changeStatus(device: Device) {
    const controller = new AbortController()
    pendingUpdate.current = controller
    setActionError(null)
    setUpdating(device.device_id)
    const nextStatus = device.status === 'online' ? 'offline' : 'online'
    void updateDeviceStatus(device.device_id, nextStatus, controller.signal)
      .then(() => {
        if (!controller.signal.aborted) {
          setIsLoading(true)
          setReloadKey((key) => key + 1)
        }
      })
      .catch((cause: unknown) => {
        if (!controller.signal.aborted) {
          setActionError(cause instanceof Error ? cause.message : 'Unable to update device status.')
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setUpdating(null)
      })
  }

  const hasActiveFilters = Boolean(search.trim() || statusFilter || typeFilter)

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
        <div className="header-actions">
          <span className="source-label">
            <span className="source-dot" aria-hidden="true" />
            FastAPI inventory
          </span>
          <span className="account-label">{user?.username} · {user?.role}</span>
          <button className="secondary-button" onClick={signOut} type="button">Log out</button>
          {user?.role === 'admin' && <button
            className="primary-button"
            onClick={() => {
              setSuccessMessage(null)
              setIsFormOpen(true)
            }}
            type="button"
          >
            Add device
          </button>}
        </div>
      </header>

      {successMessage && (
        <p className="success-message" role="status">
          {successMessage}
        </p>
      )}
      {actionError && <p className="action-error" role="alert">{actionError}</p>}

      {isFormOpen && (
        <AddDeviceForm
          onCancel={() => setIsFormOpen(false)}
          onSuccess={handleDeviceAdded}
        />
      )}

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
            value={isLoading || error ? '—' : allDevices.length}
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

      <AnalyticsPanel key={reloadKey} />

      <section aria-labelledby="inventory-heading" className="inventory-section">
        <div className="inventory-heading">
          <div>
            <p className="eyebrow">Registered hardware</p>
            <h2 id="inventory-heading">Device inventory</h2>
          </div>
          {!isLoading && !error && (
            <span className="record-count">
              {visibleDevices.length}{' '}
              {visibleDevices.length === 1 ? 'device' : 'devices'}
            </span>
          )}
        </div>

        <div
          aria-label="Filter device inventory"
          className="filter-toolbar"
          role="group"
        >
          <label className="search-field" htmlFor="device-search">
            <span className="visually-hidden">Search devices</span>
            <input
              id="device-search"
              onChange={(event) => {
                startLoading()
                setSearch(event.target.value)
              }}
              placeholder="Search by name, ID, type, or IP"
              type="search"
              value={search}
            />
          </label>
          <label className="filter-field" htmlFor="status-filter">
            <span className="visually-hidden">Filter by status</span>
            <select
              id="status-filter"
              onChange={(event) => {
                startLoading()
                const value = event.currentTarget.value
                setStatusFilter(isDeviceStatus(value) ? value : '')
              }}
              value={statusFilter}
            >
              <option value="">All statuses</option>
              <option value="online">Online</option>
              <option value="offline">Offline</option>
            </select>
          </label>
          <label className="filter-field" htmlFor="type-filter">
            <span className="visually-hidden">Filter by device type</span>
            <select
              id="type-filter"
              onChange={(event) => {
                startLoading()
                const value = event.currentTarget.value
                setTypeFilter(isDeviceType(value) ? value : '')
              }}
              value={typeFilter}
            >
              <option value="">All types</option>
              <option value="router">Router</option>
              <option value="switch">Switch</option>
              <option value="server">Server</option>
            </select>
          </label>
          <button
            className="clear-button"
            disabled={!hasActiveFilters}
            onClick={clearFilters}
            type="button"
          >
            Clear filters
          </button>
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
                {user?.role === 'admin' && <th scope="col">Action</th>}
              </tr>
            </thead>
            <tbody>
              {isLoading ? (
                <tr>
                  <td colSpan={user?.role === 'admin' ? 6 : 5} className="state-cell" role="status">
                    Loading device inventory…
                  </td>
                </tr>
              ) : error ? (
                <tr>
                  <td colSpan={user?.role === 'admin' ? 6 : 5} className="state-cell error-cell">
                    <p role="alert">Couldn’t load devices: {error}</p>
                    <button
                      className="retry-button"
                      onClick={retryLoading}
                      type="button"
                    >
                      Try again
                    </button>
                  </td>
                </tr>
              ) : visibleDevices.length === 0 ? (
                <tr>
                  <td colSpan={user?.role === 'admin' ? 6 : 5} className="state-cell">
                    {hasActiveFilters
                      ? 'No devices match these filters.'
                      : 'No devices are registered yet. Add a device to get started.'}
                  </td>
                </tr>
              ) : (
                visibleDevices.map((device) => (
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
                    {user?.role === 'admin' && <td>
                      <button className="secondary-button" type="button"
                        disabled={updating !== null}
                        onClick={() => changeStatus(device)}
                        aria-label={`Set ${device.device_id} ${device.status === 'online' ? 'offline' : 'online'}`}>
                        {updating === device.device_id ? 'Updating…' : `Set ${device.status === 'online' ? 'offline' : 'online'}`}
                      </button>
                    </td>}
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
