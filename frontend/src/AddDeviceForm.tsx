import { useEffect, useRef, useState, type FormEvent } from 'react'
import {
  ApiError,
  createDevice,
  isDeviceType,
  type Device,
  type DeviceCreate,
  type DeviceType,
} from './api'

type AddDeviceFormProps = {
  onCancel: () => void
  onSuccess: (device: Device) => void
}

type FormFields = Omit<DeviceCreate, 'device_type'> & {
  device_type: DeviceType | ''
}

const initialFields: FormFields = {
  device_id: '',
  name: '',
  device_type: '',
  ip_address: '',
}

const ipv4Pattern =
  /^(?:(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)$/

function getSubmitError(cause: unknown): string {
  if (cause instanceof ApiError && cause.status === 409) {
    return `${cause.message} Choose a unique device ID.`
  }
  if (cause instanceof ApiError && cause.status === 422) {
    return `Please check the device details. ${cause.message}`
  }
  if (cause instanceof ApiError) {
    return cause.message
  }
  return 'Could not reach the NetPulse API. Check that the backend is running and try again.'
}

function AddDeviceForm({ onCancel, onSuccess }: AddDeviceFormProps) {
  const [fields, setFields] = useState(initialFields)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const pending = useRef<AbortController | null>(null)

  useEffect(() => () => pending.current?.abort(), [])

  function updateField<Key extends keyof FormFields>(
    key: Key,
    value: FormFields[Key],
  ) {
    setFields((current) => ({ ...current, [key]: value }))
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)

    const deviceId = fields.device_id.trim()
    const name = fields.name.trim()
    const ipAddress = fields.ip_address.trim()
    if (!deviceId || !name || !fields.device_type || !ipAddress) {
      setError('Complete all fields before adding the device.')
      return
    }
    if (!ipv4Pattern.test(ipAddress)) {
      setError('Enter a valid IPv4 address, for example 192.168.80.10.')
      return
    }

    const device: DeviceCreate = {
      device_id: deviceId,
      name,
      device_type: fields.device_type,
      ip_address: ipAddress,
    }

    setIsSubmitting(true)
    const controller = new AbortController()
    pending.current = controller
    void createDevice(device, controller.signal)
      .then((result) => {
        if (!controller.signal.aborted) onSuccess(result)
      })
      .catch((cause: unknown) => {
        if (!controller.signal.aborted) setError(getSubmitError(cause))
      })
      .finally(() => {
        if (!controller.signal.aborted) setIsSubmitting(false)
      })
  }

  return (
    <section aria-labelledby="add-device-heading" className="add-device-section">
      <div className="form-heading">
        <div>
          <p className="eyebrow">Inventory management</p>
          <h2 id="add-device-heading">Add a device</h2>
        </div>
        <button
          aria-label="Close add device form"
          className="icon-button"
          onClick={onCancel}
          type="button"
        >
          ×
        </button>
      </div>

      <form className="device-form" onSubmit={handleSubmit}>
        <label className="form-field" htmlFor="device-id">
          Device ID
          <input
            autoComplete="off"
            id="device-id"
            onChange={(event) => updateField('device_id', event.target.value)}
            required
            value={fields.device_id}
          />
        </label>

        <label className="form-field" htmlFor="device-name">
          Device name
          <input
            id="device-name"
            onChange={(event) => updateField('name', event.target.value)}
            required
            value={fields.name}
          />
        </label>

        <label className="form-field" htmlFor="device-type">
          Device type
          <select
            id="device-type"
            onChange={(event) => {
              const value = event.currentTarget.value
              updateField('device_type', isDeviceType(value) ? value : '')
            }}
            required
            value={fields.device_type}
          >
            <option value="">Select a type</option>
            <option value="router">Router</option>
            <option value="switch">Switch</option>
            <option value="server">Server</option>
          </select>
        </label>

        <label className="form-field" htmlFor="device-ip">
          IPv4 address
          <input
            autoComplete="off"
            id="device-ip"
            inputMode="decimal"
            onChange={(event) => updateField('ip_address', event.target.value)}
            placeholder="192.168.80.10"
            required
            value={fields.ip_address}
          />
        </label>

        <p className="form-note">New devices are registered with online status.</p>
        {error && (
          <p className="form-error" role="alert">
            {error}
          </p>
        )}

        <div className="form-actions">
          <button
            className="secondary-button"
            disabled={isSubmitting}
            onClick={onCancel}
            type="button"
          >
            Cancel
          </button>
          <button className="primary-button" disabled={isSubmitting} type="submit">
            {isSubmitting ? 'Adding device…' : 'Add device'}
          </button>
        </div>
      </form>
    </section>
  )
}

export default AddDeviceForm
