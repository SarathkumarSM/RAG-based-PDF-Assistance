import './globals.css'
export const metadata = { title: 'PDF RAG App', description: 'Production-grade PDF RAG starter' }
export default function RootLayout({ children }: { children: React.ReactNode }) {
  return <html lang="en"><body>{children}</body></html>
}
