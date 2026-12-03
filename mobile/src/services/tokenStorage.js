import { Platform } from 'react-native';

const ACCESS_KEY = 'bb_access_token';
const REFRESH_KEY = 'bb_refresh_token';
const CSRF_KEY = 'bb_csrf_token';

// In-memory fallback when Expo SecureStore is unavailable; never persists sensitive tokens to AsyncStorage.
const _memoryStore = {};

let SecureStore = null;
if (Platform.OS !== 'web') {
  try {
    SecureStore = require('expo-secure-store');
  } catch (_e) {
    SecureStore = null;
  }
}

export function getWebCsrfToken() {
  if (Platform.OS !== 'web' || typeof document === 'undefined') {
    return _memoryStore[CSRF_KEY] || null;
  }
  const match = document.cookie.match(/(?:^|;\s*)bb_csrf_token=([^;]+)/);
  return match ? decodeURIComponent(match[1]) : (_memoryStore[CSRF_KEY] || null);
}

export function setWebCsrfToken(token) {
  if (token) {
    _memoryStore[CSRF_KEY] = token;
  }
}

export async function saveTokens({ accessToken, refreshToken, csrfToken }) {
  if (csrfToken) {
    _memoryStore[CSRF_KEY] = csrfToken;
  }
  if (Platform.OS === 'web') {
    // Web uses HttpOnly cookies for access/refresh tokens; keep accessToken in memory only for Bearer fallback if needed
    if (accessToken) _memoryStore[ACCESS_KEY] = accessToken;
    return;
  }
  if (SecureStore && SecureStore.setItemAsync) {
    if (accessToken) await SecureStore.setItemAsync(ACCESS_KEY, accessToken);
    if (refreshToken) await SecureStore.setItemAsync(REFRESH_KEY, refreshToken);
  } else {
    if (accessToken) _memoryStore[ACCESS_KEY] = accessToken;
    if (refreshToken) _memoryStore[REFRESH_KEY] = refreshToken;
  }
}

export async function getAccessToken() {
  if (Platform.OS === 'web') {
    return _memoryStore[ACCESS_KEY] || null;
  }
  if (SecureStore && SecureStore.getItemAsync) {
    return await SecureStore.getItemAsync(ACCESS_KEY);
  }
  return _memoryStore[ACCESS_KEY] || null;
}

export async function getRefreshToken() {
  if (Platform.OS === 'web') {
    return null; // Managed by HttpOnly cookie on web
  }
  if (SecureStore && SecureStore.getItemAsync) {
    return await SecureStore.getItemAsync(REFRESH_KEY);
  }
  return _memoryStore[REFRESH_KEY] || null;
}

export async function clearTokens() {
  delete _memoryStore[ACCESS_KEY];
  delete _memoryStore[REFRESH_KEY];
  delete _memoryStore[CSRF_KEY];
  if (Platform.OS !== 'web' && SecureStore && SecureStore.deleteItemAsync) {
    try {
      await SecureStore.deleteItemAsync(ACCESS_KEY);
      await SecureStore.deleteItemAsync(REFRESH_KEY);
    } catch (_e) {}
  }
}
