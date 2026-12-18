"use client";

import { createContext, useContext } from "react";

import type { Meta, StaffUser } from "./types";

type StaffContext = { meta: Meta; user: StaffUser };

const Context = createContext<StaffContext | null>(null);

export function StaffProvider({ meta, user, children }: StaffContext & { children: React.ReactNode }) {
  return <Context.Provider value={{ meta, user }}>{children}</Context.Provider>;
}

export function useStaff(): StaffContext {
  const value = useContext(Context);
  if (!value) throw new Error("useStaff must be used inside <StaffProvider>");
  return value;
}

export function useMeta(): Meta {
  return useStaff().meta;
}
