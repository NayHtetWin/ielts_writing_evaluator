import { useMemo, useState } from 'react'
import { Alert, Box, Card, CardContent, Chip, Stack, TextField, Typography } from '@mui/material'
import { DataGrid, type GridColDef, type GridRenderCellParams } from '@mui/x-data-grid'
import type { HistoryRecord } from '../../types'

type RecordsListCardProps = {
  historyLoading: boolean
  historyError: string
  historyRecords: HistoryRecord[]
  onSelectRecord: (id: number) => void
}

function formatDuration(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined) return '—'
  const mins = Math.floor(seconds / 60)
  const secs = seconds % 60
  return `${mins}:${String(secs).padStart(2, '0')}`
}

function formatBand(value: number | null | undefined): string {
  if (value === null || value === undefined) return '—'
  return value.toFixed(1)
}

const columns: GridColDef<HistoryRecord>[] = [
  {
    field: 'submitted_at',
    headerName: 'Submitted',
    flex: 1.1,
    minWidth: 170,
    valueGetter: (value: string) => new Date(value),
    valueFormatter: (value: Date) => value.toLocaleString(),
    type: 'dateTime',
  },
  {
    field: 'task_type',
    headerName: 'Task',
    width: 110,
    sortable: true,
    renderCell: (params: GridRenderCellParams<HistoryRecord, string>) => {
      const value = params.value ?? ''
      const label = value === 'task1' ? 'Task 1' : value === 'task2' ? 'Task 2' : value
      const color = value === 'task2' ? 'primary' : 'default'
      return <Chip size="small" variant="outlined" label={label} color={color} />
    },
  },
  {
    field: 'question_text',
    headerName: 'Question',
    flex: 2,
    minWidth: 220,
    sortable: false,
    renderCell: (params: GridRenderCellParams<HistoryRecord, string>) => (
      <Typography
        variant="body2"
        title={params.value ?? ''}
        sx={{
          overflow: 'hidden',
          textOverflow: 'ellipsis',
          whiteSpace: 'nowrap',
          width: '100%',
        }}
      >
        {params.value}
      </Typography>
    ),
  },
  {
    field: 'word_count',
    headerName: 'Words',
    width: 90,
    type: 'number',
    align: 'right',
    headerAlign: 'right',
  },
  {
    field: 'writing_duration_seconds',
    headerName: 'Duration',
    width: 110,
    align: 'right',
    headerAlign: 'right',
    sortable: true,
    valueFormatter: (value: number | null | undefined) => formatDuration(value),
  },
  {
    field: 'overall_band',
    headerName: 'Band',
    width: 90,
    align: 'right',
    headerAlign: 'right',
    sortable: true,
    valueFormatter: (value: number | null | undefined) => formatBand(value),
  },
  {
    field: 'status',
    headerName: 'Status',
    width: 140,
    renderCell: (params: GridRenderCellParams<HistoryRecord, string>) => {
      const status = params.value ?? ''
      const color =
        status === 'evaluated' ? 'success' : status === 'failed' ? 'error' : 'warning'
      return <Chip size="small" color={color} variant="outlined" label={status} />
    },
  },
]

export function RecordsListCard({
  historyLoading,
  historyError,
  historyRecords,
  onSelectRecord,
}: RecordsListCardProps) {
  const [searchText, setSearchText] = useState('')
  const filteredRecords = useMemo(() => {
    const query = searchText.trim().toLowerCase()
    if (!query) return historyRecords
    return historyRecords.filter((row) => {
      const haystack = [
        new Date(row.submitted_at).toLocaleString(),
        row.task_type,
        row.question_text,
        row.status,
        String(row.word_count),
        row.overall_band == null ? '' : String(row.overall_band),
      ]
        .join(' ')
        .toLowerCase()
      return haystack.includes(query)
    })
  }, [historyRecords, searchText])

  return (
    <Card elevation={2}>
      <CardContent sx={{ p: 'clamp(1rem, 2vw, 1.5rem)' }}>
        <Stack spacing={2}>
          <Typography variant="h6">My Records</Typography>
          <TextField
            size="small"
            label="Search"
            placeholder="Task, status, question..."
            value={searchText}
            onChange={(e) => setSearchText(e.target.value)}
            sx={{ maxWidth: 320 }}
          />

          {historyError ? <Alert severity="error">{historyError}</Alert> : null}

          {!historyLoading && historyRecords.length === 0 ? (
            <Typography color="text.secondary">
              No records yet. Submit your first essay to see history.
            </Typography>
          ) : (
            <Box sx={{ width: '100%' }}>
              <DataGrid<HistoryRecord>
                rows={filteredRecords}
                columns={columns}
                loading={historyLoading}
                autoHeight
                disableRowSelectionOnClick
                pageSizeOptions={[10, 25, 50]}
                initialState={{
                  pagination: { paginationModel: { pageSize: 10, page: 0 } },
                  sorting: { sortModel: [{ field: 'submitted_at', sort: 'desc' }] },
                }}
                onRowClick={(params) => onSelectRecord(params.row.id)}
                sx={{
                  border: 0,
                  '& .MuiDataGrid-row': { cursor: 'pointer' },
                  '& .MuiDataGrid-columnHeaders': { fontWeight: 700 },
                }}
              />
            </Box>
          )}
        </Stack>
      </CardContent>
    </Card>
  )
}
