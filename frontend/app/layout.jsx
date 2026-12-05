import "./globals.css";

export const metadata = { title: "NeuroRoute | Meridian Build Weekend" };

export default function Layout({ children }) {
  return <html lang="en"><body className="min-h-screen bg-stone-50 text-stone-900">{children}</body></html>;
}
