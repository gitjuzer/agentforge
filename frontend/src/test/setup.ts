import { vi } from 'vitest'
import '@testing-library/jest-dom';

class MockMediaQueryList implements MediaQueryList {
  matches = false
  media: string
  onchange: ((this: MediaQueryList, ev: MediaQueryListEvent) => unknown) | null = null

  constructor(query: string) {
    this.media = query
  }

  addListener(_callback: (this: MediaQueryList, ev: MediaQueryListEvent) => unknown): void {}
  removeListener(_callback: (this: MediaQueryList, ev: MediaQueryListEvent) => unknown): void {}
  addEventListener(
    _type: string,
    _listener: EventListenerOrEventListenerObject | null,
    _options?: boolean | AddEventListenerOptions,
  ): void {}
  removeEventListener(
    _type: string,
    _listener: EventListenerOrEventListenerObject | null,
    _options?: boolean | EventListenerOptions,
  ): void {}
  dispatchEvent(_event: Event): boolean {
    return true
  }
}

Object.defineProperty(window, 'matchMedia', {
  writable: true,
  value: vi.fn((query: string) => new MockMediaQueryList(query)),
});
