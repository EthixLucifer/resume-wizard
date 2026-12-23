import "@fontsource-variable/inter/index.css";
import "./ui.css";
export const metadata = {
  title: "Resume Wizard",
  description: "Tailor your resume with a guided review.",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
