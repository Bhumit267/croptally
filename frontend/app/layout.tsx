import type { Metadata } from "next";
import "./styles.css";

export const metadata: Metadata = {
  title: { default: "CropTally | Crop Market Intelligence", template: "%s | CropTally" },
  description: "Explore Rajasthan crop prices, compare market costs and plan your next sale.",
};

export default function Layout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en-IN"><body>{children}</body></html>;
}
