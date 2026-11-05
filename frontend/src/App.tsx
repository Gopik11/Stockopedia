import { RouterProvider } from "react-router-dom";
import { router } from "./router";
import { AuthProvider } from "./auth/AuthProvider";
import { MarketProvider } from "./market/MarketProvider";

export default function App() {
  return (
    <MarketProvider>
      <AuthProvider>
        <RouterProvider router={router} />
      </AuthProvider>
    </MarketProvider>
  );
}
