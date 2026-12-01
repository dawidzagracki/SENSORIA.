import "@testing-library/jest-dom/vitest";

// jsdom has no layout engine, so it does not provide ResizeObserver (used by the pickup map).
globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
};
