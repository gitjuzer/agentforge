/**
 * Vitest Setup File
 * Configures testing environment with common mocks and utilities
 */

import '@testing-library/jest-dom';

/**
 * Mock window.matchMedia
 * Required for components that use media queries
 */
Object.defineProperty(window, 'matchMedia', {
  writable: true,
  value: vi.fn().mockImplementation((query) => ({
    matches: false,
    media: query,
    onchange: null,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    dispatchEvent: vi.fn(),
  })),
});

/**
 * Mock IntersectionObserver
 * Required for components that use lazy loading or visibility detection
 */
global.IntersectionObserver = vi.fn(() => ({
  observe: vi.fn(),
  unobserve: vi.fn(),
  disconnect: vi.fn(),
  root: null,
  rootMargin: '',
  thresholds: [],
})) as any;

/**
 * Mock WebSocket
 * Required for real-time communication features
 */
global.WebSocket = vi.fn(() => ({
  addEventListener: vi.fn(),
  removeEventListener: vi.fn(),
  send: vi.fn(),
  close: vi.fn(),
  readyState: 1, // OPEN
  url: '',
  protocol: '',
  bufferedAmount: 0,
  binaryType: 'blob',
  onopen: null,
  onclose: null,
  onerror: null,
  onmessage: null,
})) as any;
