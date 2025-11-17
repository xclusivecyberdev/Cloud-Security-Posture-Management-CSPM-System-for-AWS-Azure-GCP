/**
 * API Service for CSPM Platform
 */
import axios from 'axios';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1';

const api = axios.create({
  baseURL: API_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Request interceptor for auth token
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('auth_token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// Response interceptor for error handling
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      // Handle unauthorized
      localStorage.removeItem('auth_token');
      window.location.href = '/login';
    }
    return Promise.reject(error);
  }
);

// API methods
export const cspmApi = {
  // Dashboard
  getDashboardOverview: () => api.get('/dashboard/overview'),
  getSecurityTrends: (days: number = 30) => api.get(`/dashboard/trends?days=${days}`),
  getFindingsByService: () => api.get('/dashboard/findings-by-service'),

  // Cloud Accounts
  listAccounts: () => api.get('/accounts'),
  createAccount: (data: any) => api.post('/accounts', data),
  getAccount: (id: string) => api.get(`/accounts/${id}`),
  deleteAccount: (id: string) => api.delete(`/accounts/${id}`),

  // Scans
  listScans: (params?: any) => api.get('/scans', { params }),
  createScan: (accountId: string) => api.post('/scans', { account_id: accountId }),
  getScan: (id: string) => api.get(`/scans/${id}`),

  // Findings
  listFindings: (params?: any) => api.get('/findings', { params }),
  getFinding: (id: string) => api.get(`/findings/${id}`),
  updateFindingStatus: (id: string, status: string) =>
    api.patch(`/findings/${id}/status`, { status }),

  // Rules
  listRules: (params?: any) => api.get('/rules', { params }),

  // Export
  exportFindingsJSON: () => api.get('/export/findings/json'),
  exportFindingsCSV: () => api.get('/export/findings/csv'),
};

export default api;
