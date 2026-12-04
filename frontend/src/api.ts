export type DeviceType = 'router' | 'switch' | 'server'
export type DeviceStatus = 'online' | 'offline'

export type Device = {
  device_id: string
  name: string
  device_type: DeviceType
  ip_address: string
  status: DeviceStatus
}

export type DeviceCreate = Pick<
  Device,
  'device_id' | 'name' | 'device_type' | 'ip_address'
>

export type DeviceFilters = {
  search?: string
  status?: DeviceStatus
  device_type?: DeviceType
}

export function isDeviceType(value: unknown): value is DeviceType {
  return value === 'router' || value === 'switch' || value === 'server'
}

export function isDeviceStatus(value: unknown): value is DeviceStatus {
  return value === 'online' || value === 'offline'
}

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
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
    isDeviceType(value.device_type) &&
    'ip_address' in value &&
    typeof value.ip_address === 'string' &&
    'status' in value &&
    isDeviceStatus(value.status)
  )
}

function errorDetail(payload: unknown): string | null {
  if (typeof payload !== 'object' || payload === null || !('detail' in payload)) {
    return null
  }

  const { detail } = payload
  if (typeof detail === 'string') {
    return detail
  }
  if (Array.isArray(detail)) {
    const messages = detail.flatMap((item) => {
      if (
        typeof item === 'object' &&
        item !== null &&
        'msg' in item &&
        typeof item.msg === 'string'
      ) {
        return [item.msg]
      }
      return []
    })
    return messages.length > 0 ? messages.join(' ') : null
  }
  return null
}

async function requestJson(path: string, init?: RequestInit): Promise<unknown> {
  const response = await fetch(path, init)
  const body = await response.text()
  let payload: unknown = null

  if (body) {
    try {
      payload = JSON.parse(body)
    } catch (cause) {
      if (response.ok) {
        throw new Error('The NetPulse API returned invalid JSON.', { cause })
      }
    }
  }

  if (!response.ok) {
    throw new ApiError(
      response.status,
      errorDetail(payload) ?? `The API returned HTTP ${response.status}.`,
    )
  }
  if (payload === null) {
    throw new Error('The NetPulse API returned an empty response.')
  }
  return payload
}

function parseDeviceList(payload: unknown): Device[] {
  if (!Array.isArray(payload) || !payload.every(isDevice)) {
    throw new Error('The NetPulse API returned an invalid device list.')
  }
  return payload
}

function parseDevice(payload: unknown): Device {
  if (!isDevice(payload)) {
    throw new Error('The NetPulse API returned an invalid device record.')
  }
  return payload
}

export async function listDevices(
  filters: DeviceFilters = {},
  signal?: AbortSignal,
): Promise<Device[]> {
  const params = new URLSearchParams()
  if (filters.search?.trim()) {
    params.set('search', filters.search.trim())
  }
  if (filters.status) {
    params.set('status', filters.status)
  }
  if (filters.device_type) {
    params.set('device_type', filters.device_type)
  }

  const query = params.toString()
  const payload = await requestJson(`/devices${query ? `?${query}` : ''}`, {
    signal,
  })
  return parseDeviceList(payload)
}

export async function createDevice(device: DeviceCreate): Promise<Device> {
  const payload = await requestJson('/devices', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(device),
  })
  return parseDevice(payload)
}
