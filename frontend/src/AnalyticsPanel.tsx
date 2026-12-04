import { useEffect, useState } from 'react'
import { getDeviceAnalytics, type DeviceAnalytics } from './api'

function AnalyticsPanel() {
  const [analytics, setAnalytics] = useState<DeviceAnalytics | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [retryKey, setRetryKey] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    void getDeviceAnalytics(controller.signal)
      .then((data) => {
        setAnalytics(data)
        setError(null)
      })
      .catch((cause: unknown) => {
        if (!controller.signal.aborted) {
          setError(
            cause instanceof Error ? cause.message : 'Unable to load analytics.',
          )
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setIsLoading(false)
        }
      })
    return () => controller.abort()
  }, [retryKey])

  return (
    <div className="analytics-section">
      {isLoading ? (
        <p className="analytics-state" role="status">Loading analytics…</p>
      ) : error ? (
        <div className="analytics-state error-cell">
          <p role="alert">Couldn’t load analytics: {error}</p>
          <button
            className="retry-button"
            onClick={() => {
              setIsLoading(true)
              setError(null)
              setRetryKey((key) => key + 1)
            }}
            type="button"
          >
            Try again
          </button>
        </div>
      ) : analytics ? (
        <>
          <DeviceDistribution analytics={analytics} />
          <AlertAnalytics analytics={analytics} />
        </>
      ) : null}
    </div>
  )
}

function DeviceDistribution({ analytics }: { analytics: DeviceAnalytics }) {
  const maxTotal = Math.max(0, ...analytics.devices_by_type.map((item) => item.total))

  return (
    <section aria-labelledby="device-analytics-heading" className="analytics-card">
      <div className="analytics-heading">
        <div>
          <p className="eyebrow">Device health</p>
          <h2 id="device-analytics-heading">Device analytics</h2>
        </div>
      </div>
      {analytics.devices_by_type.length === 0 ? (
        <p className="analytics-empty">No devices are registered yet.</p>
      ) : (
        <>
          <div className="bar-legend" aria-label="Chart legend">
            <span><i className="legend-dot online" aria-hidden="true" />Online</span>
            <span><i className="legend-dot offline" aria-hidden="true" />Offline</span>
          </div>
          <ul className="distribution-list">
            {analytics.devices_by_type.map((item) => (
              <li className="distribution-row" key={item.device_type}>
                <div className="distribution-label">
                  <span className="device-type">{item.device_type}</span>
                  <span>{item.online} online · {item.offline} offline · {item.total} total</span>
                </div>
                <div className="bar-track" aria-hidden="true">
                  <div
                    className="bar-online"
                    style={{ width: `${maxTotal ? (item.online / maxTotal) * 100 : 0}%` }}
                  />
                  <div
                    className="bar-offline"
                    style={{ width: `${maxTotal ? (item.offline / maxTotal) * 100 : 0}%` }}
                  />
                </div>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  )
}

function AlertAnalytics({ analytics }: { analytics: DeviceAnalytics }) {
  return (
    <section aria-labelledby="alert-analytics-heading" className="analytics-card">
      <div className="analytics-heading">
        <div>
          <p className="eyebrow">Alert history</p>
          <h2 id="alert-analytics-heading">Alert analytics</h2>
        </div>
      </div>
      <div className="alert-counts">
        <div><span>Total alerts</span><strong>{analytics.total_alerts}</strong></div>
        <div>
          <span>Devices with repeated alerts</span>
          <strong>{analytics.repeated_alert_devices.length}</strong>
        </div>
      </div>
      <h3>Repeated-alert devices</h3>
      {analytics.repeated_alert_devices.length === 0 ? (
        <p className="analytics-empty">No devices have repeated alerts.</p>
      ) : (
        <div className="table-scroll">
          <table>
            <caption className="visually-hidden">Devices with more than one alert</caption>
            <thead>
              <tr><th scope="col">Device ID</th><th scope="col">Name</th><th scope="col">Alerts</th></tr>
            </thead>
            <tbody>
              {analytics.repeated_alert_devices.map((device) => (
                <tr key={device.device_id}>
                  <td className="device-id">{device.device_id}</td>
                  <td className="device-name">{device.name}</td>
                  <td>{device.alert_count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <h3>Latest alerts by device</h3>
      {analytics.latest_alerts.length === 0 ? (
        <p className="analytics-empty">No alerts have been recorded yet.</p>
      ) : (
        <ul className="latest-alerts">
          {analytics.latest_alerts.map((alert) => (
            <li className="latest-alert" key={alert.id}>
              <div className="latest-alert-heading">
                <strong>{alert.name}</strong>
                <time dateTime={alert.timestamp}>
                  {new Date(alert.timestamp).toLocaleString()}
                </time>
              </div>
              <span className="device-id">{alert.device_id}</span>
              <p>{alert.message}</p>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

export default AnalyticsPanel
