import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import * as TooltipPrimitive from "@radix-ui/react-tooltip";
import { MotionConfig } from "motion/react";
import { lazy, Suspense, type ReactNode } from "react";
import { createBrowserRouter, RouterProvider, type RouteObject } from "react-router";
import { LoadingBlock } from "@/components/ui/primitives";
import { AppShell } from "@/layouts/AppShell";
import { ApiError } from "@/services/api";

const Overview = lazy(() => import("@/pages/Overview"));
const Playground = lazy(() => import("@/pages/Playground"));
const QueryAnalyzer = lazy(() => import("@/pages/QueryAnalyzer"));
const Comparison = lazy(() => import("@/pages/Comparison"));
const Experiments = lazy(() => import("@/pages/Experiments"));
const RunExplorer = lazy(() => import("@/pages/RunExplorer"));
const Methodology = lazy(() => import("@/pages/Methodology"));
const NotFound = lazy(() => import("@/pages/NotFound"));

const page = (node: ReactNode) => <Suspense fallback={<LoadingBlock label="Loading page" rows={4} />}>{node}</Suspense>;

export const routes: RouteObject[] = [
  {
    path: "/",
    element: <AppShell />,
    children: [
      { index: true, element: page(<Overview />) },
      { path: "playground", element: page(<Playground />) },
      { path: "analyzer", element: page(<QueryAnalyzer />) },
      { path: "compare", element: page(<Comparison />) },
      { path: "experiments", element: page(<Experiments />) },
      { path: "runs", element: page(<RunExplorer />) },
      { path: "methodology", element: page(<Methodology />) },
      { path: "*", element: page(<NotFound />) },
    ],
  },
];

export function makeQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        refetchOnWindowFocus: false,
        retry: (count, error) => !(error instanceof ApiError && error.status >= 400 && error.status < 500) && count < 1,
      },
    },
  });
}

export function Providers({ children, client }: { children: ReactNode; client: QueryClient }) {
  return (
    <QueryClientProvider client={client}>
      <MotionConfig reducedMotion="user">
        <TooltipPrimitive.Provider delayDuration={250}>{children}</TooltipPrimitive.Provider>
      </MotionConfig>
    </QueryClientProvider>
  );
}

const client = makeQueryClient();
const router = createBrowserRouter(routes);

export default function App() {
  return (
    <Providers client={client}>
      <RouterProvider router={router} />
    </Providers>
  );
}
