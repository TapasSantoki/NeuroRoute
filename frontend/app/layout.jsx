import "./globals.css";
import "./ui/tokens.css";
import "./ui/components.css";
import Shell from "./ui/Shell";
export const metadata = { title: "NeuroRoute | Meridian Build Weekend" };
const themeInit = `try{const t=localStorage.getItem("neuroroute.theme");document.documentElement.dataset.theme=(t==="dark"||(t==="system"&&matchMedia("(prefers-color-scheme:dark)").matches))?"dark":"light"}catch{}`;
export default function Layout({children}) {
  return <html lang="en" data-theme="light" suppressHydrationWarning><head><script dangerouslySetInnerHTML={{__html:themeInit}}/></head><body><Shell>{children}</Shell></body></html>;
}
