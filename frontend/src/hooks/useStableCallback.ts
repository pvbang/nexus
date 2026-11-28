import { useRef, useCallback, useLayoutEffect } from 'react';

/**
 * Returns a stable function reference that always calls the latest version.
 * Useful to avoid unnecessary re-renders in memoized children.
 */
export function useStableCallback<T extends (...args: unknown[]) => unknown>(callback: T): T {
  const callbackRef = useRef(callback);
  useLayoutEffect(() => {
    callbackRef.current = callback;
  });
  return useCallback((...args: unknown[]) => callbackRef.current(...args), []) as T;
}
