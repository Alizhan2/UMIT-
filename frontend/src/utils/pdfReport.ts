import jsPDF from 'jspdf'
import autoTable from 'jspdf-autotable'
import type { DiagnosticResponse } from '../types'

const RISK_COLORS: Record<string, [number, number, number]> = {
  HIGH:   [239, 68,  68],
  MEDIUM: [245, 158, 11],
  LOW:    [16,  185, 129],
}

const FIELD_LABELS: Record<string, [string, string]> = {
  wbc:       ['Лейкоциты (WBC)',  '×10⁹/л'],
  rbc:       ['Эритроциты (RBC)', '×10¹²/л'],
  hgb:       ['Гемоглобин (HGB)', 'г/л'],
  hct:       ['Гематокрит (HCT)', '%'],
  plt:       ['Тромбоциты (PLT)', '×10⁹/л'],
  neut_pct:  ['Нейтрофилы',       '%'],
  lymph_pct: ['Лимфоциты',        '%'],
  mono_pct:  ['Моноциты',         '%'],
  eos_pct:   ['Эозинофилы',       '%'],
  baso_pct:  ['Базофилы',         '%'],
}

const DEVIATION_LABELS: Record<string, string> = {
  NORMAL:        'Норма',
  LOW:           'Низкий',
  HIGH:          'Высокий',
  CRITICAL_LOW:  'Критически низкий',
  CRITICAL_HIGH: 'Критически высокий',
  MISSING:       'Отсутствует',
}

export function generateDiagnosticPDF(result: DiagnosticResponse, doctorName: string): void {
  const doc = new jsPDF({ orientation: 'portrait', unit: 'mm', format: 'a4' })
  const pageW = doc.internal.pageSize.getWidth()
  const now = new Date().toLocaleString('ru-RU')

  // ── Header bar ──────────────────────────────────────────────────────────
  doc.setFillColor(37, 99, 235)
  doc.rect(0, 0, pageW, 28, 'F')

  doc.setTextColor(255, 255, 255)
  doc.setFontSize(18)
  doc.setFont('helvetica', 'bold')
  doc.text('Umit AI', 14, 12)

  doc.setFontSize(9)
  doc.setFont('helvetica', 'normal')
  doc.text('Медицинская AI-диагностика лейкемии', 14, 19)
  doc.text(`Сформирован: ${now}`, pageW - 14, 19, { align: 'right' })

  // ── Risk banner ──────────────────────────────────────────────────────────
  const riskColor = RISK_COLORS[result.risk_level] ?? [100, 100, 100]
  doc.setFillColor(...riskColor)
  doc.roundedRect(14, 34, pageW - 28, 18, 3, 3, 'F')

  doc.setTextColor(255, 255, 255)
  doc.setFontSize(13)
  doc.setFont('helvetica', 'bold')
  const riskLabel =
    result.risk_level === 'HIGH' ? 'ВЫСОКИЙ РИСК' :
    result.risk_level === 'MEDIUM' ? 'СРЕДНИЙ РИСК' : 'НИЗКИЙ РИСК'
  doc.text(riskLabel, 20, 43)

  doc.setFontSize(9)
  doc.setFont('helvetica', 'normal')
  const probText = `Вероятность лейкемии: ${Math.round(result.leukemia_probability * 100)}%   Уверенность модели: ${Math.round(result.confidence_score * 100)}%`
  doc.text(probText, 20, 49)

  if (result.leukemia_type_label) {
    doc.text(`Тип: ${result.leukemia_type_label}`, pageW - 14, 49, { align: 'right' })
  }

  // ── Info table ───────────────────────────────────────────────────────────
  doc.setTextColor(15, 23, 42)
  doc.setFontSize(10)
  doc.setFont('helvetica', 'bold')
  doc.text('Информация о диагностике', 14, 64)

  autoTable(doc, {
    startY: 67,
    margin: { left: 14, right: 14 },
    theme: 'grid',
    styles: { fontSize: 9, cellPadding: 3, textColor: [15, 23, 42] },
    headStyles: { fillColor: [241, 245, 249], textColor: [71, 85, 105], fontStyle: 'bold' },
    body: [
      ['ID диагностики', result.diagnostic_id],
      ['ID пациента',    result.patient_id],
      ['Врач',           doctorName],
      ['Модель AI',      `${result.model_type} v${result.model_version}`],
      ['Время обработки', `${result.processing_time_ms.toFixed(0)} мс`],
      ['Дата',           now],
    ],
    columnStyles: { 0: { fontStyle: 'bold', cellWidth: 50 } },
  })

  // ── CBC Deviation table ──────────────────────────────────────────────────
  const afterInfo = (doc as jsPDF & { lastAutoTable: { finalY: number } }).lastAutoTable.finalY + 8

  doc.setFontSize(10)
  doc.setFont('helvetica', 'bold')
  doc.text('Показатели ОАК — отклонения', 14, afterInfo)

  const cbcRows = Object.entries(result.deviation_flags).map(([field, status]) => {
    const [label, unit] = FIELD_LABELS[field] ?? [field, '']
    const statusLabel = DEVIATION_LABELS[status] ?? status
    const color: [number, number, number] =
      status === 'CRITICAL_HIGH' || status === 'CRITICAL_LOW' ? [239, 68, 68] :
      status === 'HIGH' || status === 'LOW' ? [245, 158, 11] :
      status === 'NORMAL' ? [16, 185, 129] : [100, 100, 100]
    return { label, unit, statusLabel, color }
  })

  autoTable(doc, {
    startY: afterInfo + 3,
    margin: { left: 14, right: 14 },
    theme: 'striped',
    styles: { fontSize: 9, cellPadding: 3 },
    headStyles: { fillColor: [37, 99, 235], textColor: [255, 255, 255], fontStyle: 'bold' },
    head: [['Показатель', 'Единица', 'Статус']],
    body: cbcRows.map((r) => [r.label, r.unit, r.statusLabel]),
    didParseCell: (data) => {
      if (data.column.index === 2 && data.section === 'body') {
        const row = cbcRows[data.row.index]
        if (row) {
          data.cell.styles.textColor = row.color
          data.cell.styles.fontStyle = 'bold'
        }
      }
    },
  })

  // ── Key findings ─────────────────────────────────────────────────────────
  if (result.key_findings.length > 0) {
    const afterCbc = (doc as jsPDF & { lastAutoTable: { finalY: number } }).lastAutoTable.finalY + 8
    doc.setFontSize(10)
    doc.setFont('helvetica', 'bold')
    doc.setTextColor(15, 23, 42)
    doc.text('Ключевые находки', 14, afterCbc)

    doc.setFont('helvetica', 'normal')
    doc.setFontSize(9)
    result.key_findings.forEach((f, i) => {
      doc.text(`• ${f}`, 18, afterCbc + 6 + i * 6)
    })
  }

  // ── Recommendations ───────────────────────────────────────────────────────
  const afterFindings = (doc as jsPDF & { lastAutoTable: { finalY: number } }).lastAutoTable.finalY + (result.key_findings.length > 0 ? result.key_findings.length * 6 + 16 : 8)

  doc.setFillColor(...riskColor, 20)
  doc.setFillColor(riskColor[0], riskColor[1], riskColor[2])
  doc.setDrawColor(...riskColor)
  doc.setLineWidth(0.5)
  doc.roundedRect(14, afterFindings, pageW - 28, 28, 2, 2, 'S')

  doc.setFontSize(10)
  doc.setFont('helvetica', 'bold')
  doc.setTextColor(...riskColor)
  doc.text('Рекомендации врачу', 18, afterFindings + 7)

  doc.setFont('helvetica', 'normal')
  doc.setFontSize(9)
  doc.setTextColor(15, 23, 42)
  const recLines = doc.splitTextToSize(result.recommendations, pageW - 40)
  doc.text(recLines, 18, afterFindings + 14)

  // ── Footer ────────────────────────────────────────────────────────────────
  const pageH = doc.internal.pageSize.getHeight()
  doc.setFillColor(241, 245, 249)
  doc.rect(0, pageH - 14, pageW, 14, 'F')
  doc.setFontSize(7)
  doc.setTextColor(100, 116, 139)
  doc.setFont('helvetica', 'normal')
  doc.text(
    'Данный отчёт сформирован AI-системой и не заменяет заключение врача. Umit AI — медицинская платформа диагностики лейкемии.',
    pageW / 2,
    pageH - 7,
    { align: 'center' }
  )

  doc.save(`umit-diagnostic-${result.diagnostic_id.slice(0, 8)}.pdf`)
}
