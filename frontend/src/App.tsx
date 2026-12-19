function App() {
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b border-slate-200 bg-white px-4 py-3">
        <h1 className="text-lg font-semibold tracking-tight">Grounded Answer Checker</h1>
      </header>
      <main className="max-w-3xl mx-auto p-6">
        <p className="text-slate-600">
          Verify whether AI-generated answers are grounded in supplied context.
        </p>
      </main>
    </div>
  )
}

export default App
