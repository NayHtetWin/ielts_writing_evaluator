import { useCallback, useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  AppBar,
  Box,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  FormControl,
  FormControlLabel,
  InputLabel,
  MenuItem,
  Select,
  Stack,
  Switch,
  TextField,
  Toolbar,
  Typography,
  Alert,
} from '@mui/material'
import { DataGrid, type GridColDef, type GridRenderCellParams } from '@mui/x-data-grid'
import { API_BASE_URL, ApiError, api } from '../../lib/apiClient'
import type { AdminWritingQuestion } from '../../types'

type DialogState =
  | { open: false }
  | { open: true; mode: 'create'; taskType: 'task1' | 'task2' }
  | { open: true; mode: 'edit'; row: AdminWritingQuestion }

function previewText(text: string, max = 90): string {
  const t = text.replace(/\s+/g, ' ').trim()
  if (t.length <= max) return t
  return `${t.slice(0, max)}…`
}

function task1ImageSrc(url: string | null | undefined): string | null {
  if (!url) return null
  if (url.startsWith('http')) return url
  return `${API_BASE_URL}${url}`
}

function parseAiContextJson(text: string): { ok: true; value: unknown } | { ok: false; message: string } {
  const t = text.trim()
  if (!t) return { ok: true, value: null }
  try {
    const value = JSON.parse(t) as unknown
    if (value === null || typeof value !== 'object') {
      return { ok: false, message: 'AI context must be a JSON object or array.' }
    }
    return { ok: true, value }
  } catch {
    return { ok: false, message: 'AI context must be valid JSON.' }
  }
}

export function AdminQuestionsPage() {
  const navigate = useNavigate()
  const [rows, setRows] = useState<AdminWritingQuestion[]>([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [listError, setListError] = useState('')
  const [taskTypeFilter, setTaskTypeFilter] = useState<string>('')
  const [activeFilter, setActiveFilter] = useState<string>('')
  const [searchText, setSearchText] = useState('')

  const [dialog, setDialog] = useState<DialogState>({ open: false })
  const [questionText, setQuestionText] = useState('')
  const [isActive, setIsActive] = useState(true)
  const [imageFile, setImageFile] = useState<File | null>(null)
  const [imagePreviewUrl, setImagePreviewUrl] = useState<string | null>(null)
  const [aiContextText, setAiContextText] = useState('')
  const [dialogError, setDialogError] = useState('')
  const [saving, setSaving] = useState(false)
  const [generatingContext, setGeneratingContext] = useState(false)

  const [deleteTarget, setDeleteTarget] = useState<AdminWritingQuestion | null>(null)
  const [deleteError, setDeleteError] = useState('')

  const load = useCallback(async () => {
    setLoading(true)
    setListError('')
    try {
      const params: { task_type?: string; is_active?: boolean; limit: number } = { limit: 200 }
      if (taskTypeFilter === 'task1' || taskTypeFilter === 'task2') {
        params.task_type = taskTypeFilter
      }
      if (activeFilter === 'true') params.is_active = true
      if (activeFilter === 'false') params.is_active = false
      const res = await api.listAdminQuestions(params)
      setRows(res.items)
      setTotal(res.total)
    } catch (e) {
      setListError(e instanceof Error ? e.message : 'Failed to load questions.')
    } finally {
      setLoading(false)
    }
  }, [taskTypeFilter, activeFilter])

  useEffect(() => {
    void load()
  }, [load])

  const openCreate = (taskType: 'task1' | 'task2') => {
    setDialogError('')
    setQuestionText('')
    setIsActive(true)
    setImageFile(null)
    setImagePreviewUrl(null)
    setAiContextText('')
    setDialog({ open: true, mode: 'create', taskType })
  }

  const openEdit = (row: AdminWritingQuestion) => {
    setDialogError('')
    setQuestionText(row.question)
    setIsActive(row.is_active)
    setImageFile(null)
    setImagePreviewUrl(null)
    setAiContextText(
      row.task1_ai_context != null ? JSON.stringify(row.task1_ai_context, null, 2) : '',
    )
    setDialog({ open: true, mode: 'edit', row })
  }

  const closeDialog = () => {
    if (saving || generatingContext) return
    setDialog({ open: false })
    setDialogError('')
    setImageFile(null)
    setImagePreviewUrl(null)
    setAiContextText('')
  }

  useEffect(() => {
    if (!imageFile) {
      setImagePreviewUrl(null)
      return
    }
    const objectUrl = URL.createObjectURL(imageFile)
    setImagePreviewUrl(objectUrl)
    return () => {
      URL.revokeObjectURL(objectUrl)
    }
  }, [imageFile])

  const handleGenerateContext = async () => {
    if (!showImageField) return
    if (!imageFile) {
      setDialogError('Select a Task 1 image first.')
      return
    }
    setDialogError('')
    setGeneratingContext(true)
    try {
      const res = await api.generateAdminTask1Context({
        image: imageFile,
        description: questionText,
      })
      setAiContextText(JSON.stringify(res.task1_ai_context, null, 2))
    } catch (e) {
      setDialogError(e instanceof ApiError ? e.message : 'Failed to generate context.')
    } finally {
      setGeneratingContext(false)
    }
  }

  const handleSave = async () => {
    setDialogError('')
    if (!dialog.open) return

    if (dialog.mode === 'create') {
      if (dialog.taskType === 'task2') {
        if (!questionText.trim()) {
          setDialogError('Question text is required.')
          return
        }
        setSaving(true)
        try {
          await api.createAdminQuestionTask2({
            task_type: 'task2',
            question: questionText.trim(),
            is_active: isActive,
          })
          closeDialog()
          await load()
        } catch (e) {
          setDialogError(e instanceof ApiError ? e.message : 'Save failed.')
        } finally {
          setSaving(false)
        }
        return
      }

      if (!questionText.trim()) {
        setDialogError('Description is required.')
        return
      }
      if (!imageFile) {
        setDialogError('Image is required for Task 1.')
        return
      }
      const aiParsed = parseAiContextJson(aiContextText)
      if (!aiParsed.ok) {
        setDialogError('message' in aiParsed ? aiParsed.message : 'AI context must be valid JSON.')
        return
      }
      setSaving(true)
      try {
        await api.createAdminQuestionTask1({
          description: questionText.trim(),
          image: imageFile,
          is_active: isActive,
          task1AiContextJson: aiContextText.trim() || undefined,
        })
        closeDialog()
        await load()
      } catch (e) {
        setDialogError(e instanceof ApiError ? e.message : 'Save failed.')
      } finally {
        setSaving(false)
      }
      return
    }

    const row = dialog.row
    if (!questionText.trim()) {
      setDialogError(row.task_type === 'task1' ? 'Description is required.' : 'Question text is required.')
      return
    }

    if (row.task_type === 'task1') {
      const aiParsed = parseAiContextJson(aiContextText)
      if (!aiParsed.ok) {
        setDialogError('message' in aiParsed ? aiParsed.message : 'AI context must be valid JSON.')
        return
      }
    }

    setSaving(true)
    try {
      if (row.task_type === 'task1' && imageFile) {
        await api.patchAdminQuestionMultipart(row.id, {
          description: questionText.trim(),
          is_active: isActive,
          image: imageFile,
          ...(aiContextText.trim()
            ? { task1AiContextJson: aiContextText.trim() }
            : {}),
        })
      } else if (row.task_type === 'task1') {
        const t = aiContextText.trim()
        let task1_ai_context: unknown | null = null
        if (t) {
          task1_ai_context = JSON.parse(t) as unknown
        }
        await api.patchAdminQuestionJson(row.id, {
          question: questionText.trim(),
          is_active: isActive,
          task1_ai_context,
        })
      } else {
        await api.patchAdminQuestionJson(row.id, {
          question: questionText.trim(),
          is_active: isActive,
        })
      }
      closeDialog()
      await load()
    } catch (e) {
      setDialogError(e instanceof ApiError ? e.message : 'Save failed.')
    } finally {
      setSaving(false)
    }
  }

  const toggleActive = useCallback(async (row: AdminWritingQuestion) => {
    setListError('')
    try {
      await api.patchAdminQuestionJson(row.id, { is_active: !row.is_active })
      await load()
    } catch (e) {
      setListError(e instanceof Error ? e.message : 'Update failed.')
    }
  }, [load])

  const confirmDelete = async () => {
    if (!deleteTarget) return
    setDeleteError('')
    try {
      await api.deleteAdminQuestion(deleteTarget.id)
      setDeleteTarget(null)
      await load()
    } catch (e) {
      setDeleteError(e instanceof ApiError ? e.message : 'Delete failed.')
    }
  }

  const handleLogout = () => {
    api.logout()
    navigate('/', { replace: true })
  }

  const columns: GridColDef<AdminWritingQuestion>[] = useMemo(
    () => [
      { field: 'id', headerName: 'ID', width: 70 },
      { field: 'task_type', headerName: 'Task', width: 90 },
      {
        field: 'question',
        headerName: 'Preview',
        flex: 1,
        minWidth: 160,
        valueGetter: (_v, row) => previewText(row.question),
      },
      {
        field: 'task1_image_url',
        headerName: 'Image',
        width: 88,
        sortable: false,
        renderCell: (params: GridRenderCellParams<AdminWritingQuestion>) => {
          if (params.row.task_type !== 'task1') return '—'
          const src = task1ImageSrc(params.row.task1_image_url)
          if (!src) return '—'
          return (
            <Box sx={{ py: 0.5, display: 'flex', alignItems: 'center' }}>
              <img
                src={src}
                alt=""
                style={{ width: 48, height: 48, objectFit: 'cover', borderRadius: 4 }}
              />
            </Box>
          )
        },
      },
      { field: 'is_active', headerName: 'Active', width: 90, type: 'boolean' },
      {
        field: 'created_at',
        headerName: 'Created',
        minWidth: 160,
        valueFormatter: (v: string) => (v ? new Date(v).toLocaleString() : ''),
      },
      {
        field: 'actions',
        headerName: 'Actions',
        width: 280,
        sortable: false,
        renderCell: (params: GridRenderCellParams<AdminWritingQuestion>) => (
          <Stack direction="row" spacing={0.5} sx={{ py: 0.5 }}>
            <Button size="small" onClick={() => openEdit(params.row)}>
              Edit
            </Button>
            <Button size="small" onClick={() => void toggleActive(params.row)}>
              {params.row.is_active ? 'Deactivate' : 'Activate'}
            </Button>
            <Button size="small" color="error" onClick={() => setDeleteTarget(params.row)}>
              Delete
            </Button>
          </Stack>
        ),
      },
    ],
    [toggleActive],
  )

  const filteredRows = useMemo(() => {
    const query = searchText.trim().toLowerCase()
    if (!query) return rows
    return rows.filter((row) => {
      const haystack = `${row.id} ${row.task_type} ${row.question} ${row.is_active ? 'active' : 'inactive'}`.toLowerCase()
      return haystack.includes(query)
    })
  }, [rows, searchText])

  const dialogTitle =
    dialog.open && dialog.mode === 'create'
      ? dialog.taskType === 'task1'
        ? 'Create Task 1 question'
        : 'Create Task 2 question'
      : dialog.open && dialog.mode === 'edit'
        ? `Edit question #${dialog.row.id}`
        : ''

  const showImageField =
    dialog.open &&
    ((dialog.mode === 'create' && dialog.taskType === 'task1') ||
      (dialog.mode === 'edit' && dialog.row.task_type === 'task1'))

  return (
    <Box sx={{ minHeight: '100vh', bgcolor: 'background.default' }}>
      <AppBar
        position="sticky"
        color="transparent"
        elevation={0}
        sx={{ borderBottom: 1, borderColor: 'divider', backdropFilter: 'blur(12px)' }}
      >
        <Toolbar
          sx={{
            width: 'min(1200px, calc(100% - clamp(1rem, 2vw, 2rem)))',
            mx: 'auto',
            gap: 2,
            flexWrap: 'wrap',
          }}
        >
          <Typography variant="h6" component="h1" sx={{ mr: 'auto' }}>
            Admin · Questions
          </Typography>
          <Typography variant="body2" color="text.secondary">
            {total} total
          </Typography>
          {/* <Button component={RouterLink} to="/" color="inherit" variant="outlined">
            Learner app
          </Button> */}
          <Button color="inherit" variant="outlined" onClick={handleLogout}>
            Log out
          </Button>
        </Toolbar>
      </AppBar>

      <Box
        sx={{
          width: 'min(1200px, calc(100% - clamp(1rem, 2.5vw, 3rem)))',
          mx: 'auto',
          mt: 2,
          mb: 4,
        }}
      >
        <Stack direction={{ xs: 'column', md: 'row' }} spacing={2} sx={{ mb: 2 }} alignItems={{ md: 'center' }}>
          <FormControl size="small" sx={{ minWidth: 140 }}>
            <InputLabel id="ft-task">Task type</InputLabel>
            <Select
              labelId="ft-task"
              label="Task type"
              value={taskTypeFilter}
              onChange={(e) => setTaskTypeFilter(e.target.value)}
            >
              <MenuItem value="">All</MenuItem>
              <MenuItem value="task1">Task 1</MenuItem>
              <MenuItem value="task2">Task 2</MenuItem>
            </Select>
          </FormControl>
          <FormControl size="small" sx={{ minWidth: 140 }}>
            <InputLabel id="ft-act">Active</InputLabel>
            <Select
              labelId="ft-act"
              label="Active"
              value={activeFilter}
              onChange={(e) => setActiveFilter(e.target.value)}
            >
              <MenuItem value="">All</MenuItem>
              <MenuItem value="true">Active</MenuItem>
              <MenuItem value="false">Inactive</MenuItem>
            </Select>
          </FormControl>
          <TextField
            size="small"
            label="Search"
            placeholder="ID, task, question..."
            value={searchText}
            onChange={(e) => setSearchText(e.target.value)}
            sx={{ minWidth: { xs: '100%', md: 260 } }}
          />
          <Stack direction="row" spacing={1} sx={{ ml: { md: 'auto' } }}>
            <Button variant="contained" onClick={() => openCreate('task1')}>
              New Task 1
            </Button>
            <Button variant="contained" onClick={() => openCreate('task2')}>
              New Task 2
            </Button>
          </Stack>
        </Stack>

        {listError ? (
          <Alert severity="error" sx={{ mb: 2 }}>
            {listError}
          </Alert>
        ) : null}

        <DataGrid
          rows={filteredRows}
          columns={columns}
          loading={loading}
          getRowId={(r) => r.id}
          disableRowSelectionOnClick
          pageSizeOptions={[10, 25, 50, 100]}
          initialState={{ pagination: { paginationModel: { pageSize: 25 } } }}
          sx={{
            border: '1px solid',
            borderColor: 'divider',
            borderRadius: 2,
            minHeight: 420,
            '& .MuiDataGrid-cell': { alignItems: 'center', display: 'flex' },
          }}
        />
      </Box>

      <Dialog open={dialog.open} onClose={closeDialog} maxWidth="md" fullWidth>
        <DialogTitle>{dialogTitle}</DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ mt: 1 }}>
            {dialogError ? <Alert severity="error">{dialogError}</Alert> : null}
            <TextField
              label={showImageField ? 'Description' : 'Question'}
              value={questionText}
              onChange={(e) => setQuestionText(e.target.value)}
              multiline
              minRows={4}
              fullWidth
              required
            />
            {showImageField ? (
              <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1}>
                <Button variant="outlined" component="label">
                  {dialog.open && dialog.mode === 'edit' ? 'Replace image (optional)' : 'Choose image'}
                  <input
                    type="file"
                    hidden
                    accept="image/jpeg,image/png,image/webp"
                    onChange={(e) => setImageFile(e.target.files?.[0] ?? null)}
                  />
                </Button>
                <Button
                  variant="contained"
                  onClick={() => void handleGenerateContext()}
                  disabled={!imageFile || saving || generatingContext}
                >
                  {generatingContext ? 'Generating...' : 'Generate Context'}
                </Button>
              </Stack>
            ) : null}
            {imageFile ? (
              <Typography variant="body2" color="text.secondary">
                Selected: {imageFile.name}
              </Typography>
            ) : null}
            {showImageField && (imagePreviewUrl || (dialog.open && dialog.mode === 'edit'
              ? task1ImageSrc(dialog.row.task1_image_url)
              : null)) ? (
              <Box
                sx={{
                  border: '1px solid',
                  borderColor: 'divider',
                  borderRadius: 1,
                  p: 1,
                  width: 260,
                }}
              >
                <Typography variant="caption" color="text.secondary">
                  Task 1 image preview
                </Typography>
                <Box
                  component="img"
                  src={
                    imagePreviewUrl ||
                    (dialog.open && dialog.mode === 'edit'
                      ? task1ImageSrc(dialog.row.task1_image_url) || ''
                      : '')
                  }
                  alt="Task 1 preview"
                  sx={{ mt: 0.75, width: '100%', maxHeight: 180, objectFit: 'contain', borderRadius: 1 }}
                />
              </Box>
            ) : null}
            {showImageField ? (
              <TextField
                label="AI context (JSON, optional)"
                value={aiContextText}
                onChange={(e) => setAiContextText(e.target.value)}
                multiline
                minRows={6}
                fullWidth
                placeholder='{"chart_type":"Bar Chart","topic":"…"}'
                helperText="Structured data for Task 1 AI evaluation. Not shown to learners."
              />
            ) : null}
            <FormControlLabel
              control={<Switch checked={isActive} onChange={(e) => setIsActive(e.target.checked)} />}
              label="Active"
            />
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button onClick={closeDialog} disabled={saving || generatingContext}>
            Cancel
          </Button>
          <Button
            variant="contained"
            onClick={() => void handleSave()}
            disabled={saving || generatingContext}
          >
            Save
          </Button>
        </DialogActions>
      </Dialog>

      <Dialog open={Boolean(deleteTarget)} onClose={() => setDeleteTarget(null)}>
        <DialogTitle>Delete question?</DialogTitle>
        <DialogContent>
          {deleteError ? <Alert severity="error">{deleteError}</Alert> : null}
          <Typography variant="body2">
            {deleteTarget
              ? `Delete #${deleteTarget.id} (${deleteTarget.task_type})? This fails if submissions reference it.`
              : null}
          </Typography>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDeleteTarget(null)}>Cancel</Button>
          <Button color="error" variant="contained" onClick={() => void confirmDelete()}>
            Delete
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  )
}
