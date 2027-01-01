"use client";
import { QueryClient, QueryClientProvider, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { MotionConfig } from "motion/react";
import { useRouter } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { useMotion } from "./motion";
import { api, ApiError, onSessionEnd, refreshSession, setToken } from "./api";
import type { Me } from "./types";
import { Toaster, useToast } from "@/components/toast";

interface Session { me: Me | null; state: "loading" | "in" | "out" | "error"; enter: (token: string) => Promise<void>; leave: () => Promise<void>; reload: () => Promise<void> }
const Context = createContext<Session | null>(null);
export const useSession = () => useContext(Context)!;
export function useMe() { return useSession().me!; }
export function useCan() { const me = useMe(); return (permission: string) => me.verified && me.permissions.includes(permission); }

function SessionProvider({ children }: { children: React.ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [state, setState] = useState<Session["state"]>("loading");
  const queries = useQueryClient();
  const router = useRouter();

  const reload = useCallback(async () => { setMe(await api<Me>("/auth/me")); setState("in"); }, []);
  const clear = useCallback(() => { setToken(null); setMe(null); setState("out"); queries.clear(); }, [queries]);

  useEffect(() => {
    onSessionEnd(clear);
    refreshSession().then((ok) => (ok ? reload() : setState("out"))).catch(() => setState("error"));
  }, [clear, reload]);

  const value = useMemo<Session>(() => ({
    me, state, reload,
    enter: async (token) => { queries.clear(); setToken(token); await reload(); },
    leave: async () => { await api("/auth/logout", "POST").catch(() => {}); clear(); router.replace("/login"); },
  }), [me, state, reload, clear, queries, router]);
  return <Context.Provider value={value}>{children}</Context.Provider>;
}

export function Providers({ children }: { children: React.ReactNode }) {
  const [client] = useState(() => new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 15_000, refetchOnWindowFocus: false,
        // Refusals and missing records will not change; a lost connection might.
        retry: (count, error) => count < 2 && !(error instanceof ApiError && error.status > 0 && error.status < 500),
      },
    },
  }));
  const calm = useMotion().choice === "calm";
  return (
    <QueryClientProvider client={client}>
      <MotionConfig reducedMotion={calm ? "always" : "user"}>
        <Toaster><SessionProvider>{children}</SessionProvider></Toaster>
      </MotionConfig>
    </QueryClientProvider>
  );
}

export function useGet<T>(path: string | null, options: { refetchInterval?: number | ((data: T | undefined) => number | false) } = {}) {
  const { refetchInterval } = options;
  return useQuery<T>({
    queryKey: [path], queryFn: () => api<T>(path!), enabled: path !== null,
    refetchInterval: typeof refetchInterval === "function" ? (query) => refetchInterval(query.state.data as T | undefined) : refetchInterval,
  });
}

/** Loads everything on screen again after a change. A first load still under way began before the change:
 *  the query library would reuse its old answer, so it is stopped and started again. */
export async function renew(queries: QueryClient) {
  await queries.cancelQueries({ predicate: (q) => q.state.data === undefined && q.state.fetchStatus === "fetching" });
  await queries.invalidateQueries();
}

/** Run a change, tell the user, and refresh whatever is on screen. */
export function useAction<Input = void, Output = unknown>(run: (input: Input) => Promise<Output>, done?: string | ((output: Output) => string | void)) {
  const queries = useQueryClient();
  const toast = useToast();
  return useMutation<Output, Error, Input>({
    mutationFn: run,
    onSuccess: (output) => {
      renew(queries);
      const message = typeof done === "function" ? done(output) : done;
      if (message) toast(message);
    },
    onError: (error) => toast(error.message, "error"),
  });
}
