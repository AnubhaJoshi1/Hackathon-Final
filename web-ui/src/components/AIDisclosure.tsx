/** AI disclosure banner — shown at all times per NFR-CH-13. */

export function AIDisclosure() {
  return (
    <div className="bg-amber-50 border-b border-amber-200 px-4 py-2 text-sm text-amber-800">
      <span className="font-medium">AI-Powered Assistant</span> — You are interacting with an
      AI system. Responses are generated from CMDB data and may contain errors. Please verify
      critical information independently.
    </div>
  )
}
