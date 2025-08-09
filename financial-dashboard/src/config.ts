// API設定
export const API_BASE_URL = process.env.REACT_APP_API_BASE_URL || 'http://localhost:3001';

export const API_ENDPOINTS = {
  companies: '/companies',
  company: (name: string) => `/company/${encodeURIComponent(name)}`,
  search: (query: string) => `/search?q=${encodeURIComponent(query)}`,
  compare: (names: string[]) => `/compare?ids=${names.map(name => encodeURIComponent(name)).join(',')}`
};