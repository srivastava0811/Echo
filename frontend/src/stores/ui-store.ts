"use client";

import { createContext, useContext } from "react";

export interface UiContextValue {
  mobileNavOpen: boolean;
  setMobileNavOpen: (open: boolean) => void;
  sidebarCollapsed: boolean;
  toggleSidebarCollapsed: () => void;
}

export const UiContext = createContext<UiContextValue>({
  mobileNavOpen: false,
  setMobileNavOpen: () => {},
  sidebarCollapsed: false,
  toggleSidebarCollapsed: () => {},
});

export function useUiStore(): UiContextValue {
  return useContext(UiContext);
}
