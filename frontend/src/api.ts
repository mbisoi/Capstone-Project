export type DeviceType = 'router' | 'switch' | 'server'
export type DeviceStatus = 'online' | 'offline'

export type UserProfile = {
  id: number
  username: string
  role: 'admin' | 'viewer'
  is_active: boolean
  created_at: string
}

let activeToken: string | null = null
let onUnauthorized: (() => void) | null = null

export function setApiSession(token: string | null, onExpired: (() => void) | null) {
  activeToken = token
  onUnauthorized = onExpired
}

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

export type DeviceTypeAnalytics = {
  device_type: DeviceType
  total: number
  online: number
  offline: number
}

export type DeviceAlertCount = {
  device_id: string
  name: string
  alert_count: number
}

export type LatestDeviceAlert = {
  id: number
  device_id: string
  name: string
  message: string
  timestamp: string
}

export type DeviceAnalytics = {
  total_devices: number
  online_devices: number
  offline_devices: number
  devices_by_type: DeviceTypeAnalytics[]
  total_alerts: number
  alerts_per_device: DeviceAlertCount[]
  repeated_alert_devices: DeviceAlertCount[]
  latest_alerts: LatestDeviceAlert[]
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

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function isCount(value: unknown): value is number {
  return typeof value === 'number' && Number.isSafeInteger(value) && value >= 0
}

function isDeviceTypeAnalytics(value: unknown): value is DeviceTypeAnalytics {
  return (
    isRecord(value) &&
    isDeviceType(value.device_type) &&
    isCount(value.total) &&
    isCount(value.online) &&
    isCount(value.offline)
  )
}

function isDeviceAlertCount(value: unknown): value is DeviceAlertCount {
  return (
    isRecord(value) &&
    typeof value.device_id === 'string' &&
    typeof value.name === 'string' &&
    isCount(value.alert_count)
  )
}

function isLatestDeviceAlert(value: unknown): value is LatestDeviceAlert {
  return (
    isRecord(value) &&
    isCount(value.id) &&
    typeof value.device_id === 'string' &&
    typeof value.name === 'string' &&
    typeof value.message === 'string' &&
    typeof value.timestamp === 'string' &&
    !Number.isNaN(Date.parse(value.timestamp))
  )
}

function isDeviceAnalytics(value: unknown): value is DeviceAnalytics {
  return (
    isRecord(value) &&
    isCount(value.total_devices) &&
    isCount(value.online_devices) &&
    isCount(value.offline_devices) &&
    Array.isArray(value.devices_by_type) &&
    value.devices_by_type.every(isDeviceTypeAnalytics) &&
    isCount(value.total_alerts) &&
    Array.isArray(value.alerts_per_device) &&
    value.alerts_per_device.every(isDeviceAlertCount) &&
    Array.isArray(value.repeated_alert_devices) &&
    value.repeated_alert_devices.every(isDeviceAlertCount) &&
    Array.isArray(value.latest_alerts) &&
    value.latest_alerts.every(isLatestDeviceAlert)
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

async function requestJson(
  path: string,
  init?: RequestInit,
  token: string | null = activeToken,
): Promise<unknown> {
  const headers = new Headers(init?.headers)
  if (token) headers.set('Authorization', `Bearer ${token}`)
  const response = await fetch(path, { ...init, headers })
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
    if (response.status === 401 && token && token === activeToken) {
      onUnauthorized?.()
    }
    throw new ApiError(
      response.status,
      response.status === 403
        ? 'You do not have permission to perform this action.'
        : response.status === 422
          ? 'Please check the submitted information.'
          : errorDetail(payload) ?? `The API returned HTTP ${response.status}.`,
    )
  }
  if (payload === null) {
    throw new Error('The NetPulse API returned an empty response.')
  }
  return payload
}

export async function login(
  username: string,
  password: string,
  signal: AbortSignal,
): Promise<{ token: string; user: UserProfile }> {
  const tokenData = await requestJson('/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
    signal,
  }, null)
  if (!isRecord(tokenData) || typeof tokenData.access_token !== 'string' || tokenData.token_type !== 'bearer') {
    throw new Error('The NetPulse API returned an invalid login response.')
  }
  const profile = await requestJson('/auth/me', { signal }, tokenData.access_token)
  if (
    !isRecord(profile) ||
    typeof profile.id !== 'number' ||
    typeof profile.username !== 'string' ||
    (profile.role !== 'admin' && profile.role !== 'viewer') ||
    typeof profile.is_active !== 'boolean' ||
    typeof profile.created_at !== 'string'
  ) {
    throw new Error('The NetPulse API returned an invalid profile.')
  }
  return {
    token: tokenData.access_token,
    user: {
      id: profile.id,
      username: profile.username,
      role: profile.role,
      is_active: profile.is_active,
      created_at: profile.created_at,
    },
  }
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

export async function createDevice(device: DeviceCreate, signal?: AbortSignal): Promise<Device> {
  const payload = await requestJson('/devices', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(device),
    signal,
  })
  return parseDevice(payload)
}

export async function updateDeviceStatus(
  deviceId: string,
  status: DeviceStatus,
  signal?: AbortSignal,
): Promise<Device> {
  const payload = await requestJson(`/devices/${encodeURIComponent(deviceId)}/status`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ status }),
    signal,
  })
  return parseDevice(payload)
}

export async function getDeviceAnalytics(
  signal?: AbortSignal,
): Promise<DeviceAnalytics> {
  const payload = await requestJson('/analytics/devices', { signal })
  if (!isDeviceAnalytics(payload)) {
    throw new Error('The NetPulse API returned invalid analytics.')
  }
  return payload
}
