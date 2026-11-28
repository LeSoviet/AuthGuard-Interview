import { DemoBanner } from "@/components/demo-banner";
import "./globals.css";

export default function RootLayout({
  children,
}: LayoutProps<"/">) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="min-h-full flex flex-col font-sans">
        <DemoBanner />
        {children}
      </body>
    </html>
  );
}
