import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AdminQuestionsPage } from './components/admin/AdminQuestionsPage'
import { AdminRoute } from './components/admin/AdminRoute'
import LearnerApp from './LearnerApp'

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/admin" element={<AdminRoute />}>
          <Route index element={<AdminQuestionsPage />} />
        </Route>
        <Route path="/" element={<LearnerApp />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  )
}
