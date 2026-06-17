import {
  Paper,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
} from "@mui/material";

export default function EmployeeTable({ employees, onSelect, selectedId }) {
  return (
    <TableContainer component={Paper} variant="outlined">
      <Table size="small">
        <TableHead>
          <TableRow>
            <TableCell>Name</TableCell>
            <TableCell>Title</TableCell>
            <TableCell>Department</TableCell>
            <TableCell sx={{ display: { xs: "none", sm: "table-cell" } }}>Email</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {employees.length === 0 && (
            <TableRow>
              <TableCell colSpan={4}>No employees found.</TableCell>
            </TableRow>
          )}
          {employees.map((e) => (
            <TableRow
              key={e.id}
              hover={!!onSelect}
              selected={e.id === selectedId}
              onClick={onSelect ? () => onSelect(e) : undefined}
              sx={{ cursor: onSelect ? "pointer" : "default" }}
            >
              <TableCell>
                {e.first_name} {e.last_name}
              </TableCell>
              <TableCell>{e.job_title}</TableCell>
              <TableCell>{e.department ? e.department.name : "—"}</TableCell>
              <TableCell sx={{ display: { xs: "none", sm: "table-cell" } }}>{e.email}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  );
}
