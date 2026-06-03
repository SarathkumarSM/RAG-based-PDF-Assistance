'use client'

import { useState } from 'react'
import { Upload, Search, FileText, Database, Brain, Loader2 } from 'lucide-react'

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

type Source = { document_id: string; filename: string; page: number; score: number; text: string }

export default function Home() {
  const [file, setFile] = useState<File | null>(null)
  const [query, setQuery] = useState('')
  const [answer, setAnswer] = useState('')
  const [sources, setSources] = useState<Source[]>([])
  const [status, setStatus] = useState('Ready')
  const [loading, setLoading] = useState(false)

  async function uploadPdf() {
    if (!file) return
    setLoading(true)
    setStatus('Uploading and indexing PDF...')
    const form = new FormData()
    form.append('file', file)
    const res = await fetch(`${API_URL}/documents/upload`, { method: 'POST', body: form })
    const data = await res.json()
    setStatus(res.ok ? `Indexed ${data.chunks_indexed} chunks from ${data.filename}` : data.detail)
    setLoading(false)
  }

  async function askQuestion() {
    setLoading(true)
    setStatus('Retrieving best chunks and generating answer...')
    const res = await fetch(`${API_URL}/rag/query`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query, top_k: 5 }),
    })
    const data = await res.json()
    if (!res.ok) {
      setStatus(data.detail || 'Query failed')
    } else {
      setAnswer(data.answer)
      setSources(data.sources)
      setStatus('Done')
    }
    setLoading(false)
  }

  return (
    <main className="min-h-screen p-6 text-slate-900">
      <div className="mx-auto max-w-6xl space-y-6">
        <section>
          <p className="mb-2 inline-flex rounded-full bg-white px-4 py-2 text-sm shadow-sm">Production PDF RAG</p>
          <h1 className="text-4xl font-bold">Upload PDFs. Ask questions. Get sourced answers.</h1>
          <p className="mt-2 max-w-3xl text-slate-600">Next.js frontend with FastAPI, OpenAI embeddings/LLM, and Qdrant retrieval.</p>
        </section>

        <section className="grid gap-4 md:grid-cols-5">
          {[
            [Upload, 'Upload PDF'], [FileText, 'Parse & Chunk'], [Database, 'Vector Store'], [Search, 'Retrieve Top-K'], [Brain, 'LLM Answer']
          ].map(([Icon, label]: any) => (
            <div key={label} className="rounded-2xl bg-white p-5 shadow-sm">
              <Icon className="mb-3 h-6 w-6" />
              <div className="font-semibold">{label}</div>
            </div>
          ))}
        </section>

        <section className="grid gap-6 lg:grid-cols-[360px_1fr]">
          <div className="rounded-2xl bg-white p-5 shadow-sm">
            <h2 className="mb-3 text-xl font-semibold">Document Upload</h2>
            <input type="file" accept=".pdf" onChange={(e) => setFile(e.target.files?.[0] || null)} className="mb-4 w-full rounded-xl border p-3" />
            <button onClick={uploadPdf} disabled={!file || loading} className="w-full rounded-xl bg-slate-900 px-4 py-3 font-medium text-white disabled:opacity-50">
              {loading ? 'Working...' : 'Upload & Index'}
            </button>
            <p className="mt-4 rounded-xl bg-slate-100 p-3 text-sm">{status}</p>
          </div>

          <div className="space-y-6">
            <div className="rounded-2xl bg-white p-5 shadow-sm">
              <h2 className="mb-3 text-xl font-semibold">Ask Your PDFs</h2>
              <div className="flex gap-3">
                <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Ask a question..." className="min-h-12 flex-1 rounded-xl border px-4" />
                <button onClick={askQuestion} disabled={!query || loading} className="rounded-xl bg-slate-900 px-5 font-medium text-white disabled:opacity-50">
                  {loading ? <Loader2 className="animate-spin" /> : 'Ask'}
                </button>
              </div>
            </div>

            {answer && <div className="rounded-2xl bg-white p-5 shadow-sm"><h2 className="mb-3 text-xl font-semibold">Answer</h2><p className="whitespace-pre-wrap leading-7 text-slate-700">{answer}</p></div>}

            {sources.length > 0 && <div className="rounded-2xl bg-white p-5 shadow-sm"><h2 className="mb-3 text-xl font-semibold">Retrieved Sources</h2><div className="space-y-3">{sources.map((s, i) => <div key={i} className="rounded-xl border p-4"><div className="font-medium">{s.filename} · page {s.page} · score {(s.score * 100).toFixed(1)}%</div><p className="mt-2 line-clamp-4 text-sm leading-6 text-slate-600">{s.text}</p></div>)}</div></div>}
          </div>
        </section>
      </div>
    </main>
  )
}
