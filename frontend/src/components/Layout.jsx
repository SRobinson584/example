import { useState } from "react";
import {
  AppBar,
  Box,
  Button,
  Chip,
  Divider,
  Drawer,
  IconButton,
  List,
  ListItemButton,
  ListItemIcon,
  ListItemText,
  Toolbar,
  Typography,
} from "@mui/material";
import MenuIcon from "@mui/icons-material/Menu";
import LogoutIcon from "@mui/icons-material/Logout";
import { useAuth } from "../auth";
import { useIsDesktop } from "../responsive";

const DRAWER_WIDTH = 240;

// Responsive app shell:
// - desktop (>=900px): a permanent sidebar Drawer for navigation
// - mobile (<900px):   a hamburger button opens a temporary Drawer
export default function Layout({ title, subtitle, nav = [], current, onNavigate, children }) {
  const { user, logout } = useAuth();
  const isDesktop = useIsDesktop();
  const [mobileOpen, setMobileOpen] = useState(false);
  const hasNav = nav.length > 0;

  const handleNavigate = (value) => {
    onNavigate?.(value);
    setMobileOpen(false); // close the drawer after picking an item on mobile
  };

  const drawerContent = (
    <div>
      <Toolbar /> {/* spacer so nav sits below the fixed AppBar */}
      <Divider />
      <List>
        {nav.map((item) => (
          <ListItemButton
            key={item.value}
            selected={current === item.value}
            onClick={() => handleNavigate(item.value)}
          >
            {item.icon && <ListItemIcon>{item.icon}</ListItemIcon>}
            <ListItemText primary={item.label} />
          </ListItemButton>
        ))}
      </List>
    </div>
  );

  return (
    <Box sx={{ display: "flex", minHeight: "100vh" }}>
      <AppBar position="fixed" color="default" elevation={1} sx={{ zIndex: (t) => t.zIndex.drawer + 1 }}>
        <Toolbar sx={{ gap: 1 }}>
          {hasNav && !isDesktop && (
            <IconButton edge="start" color="inherit" aria-label="open navigation"
              onClick={() => setMobileOpen(true)}>
              <MenuIcon />
            </IconButton>
          )}
          <Box sx={{ flexGrow: 1, minWidth: 0 }}>
            <Typography variant="h6" noWrap>{title}</Typography>
            {subtitle && (
              <Typography variant="caption" color="text.secondary" noWrap component="div">
                {subtitle}
              </Typography>
            )}
          </Box>
          <Chip label={user.role} color="primary" size="small" sx={{ textTransform: "uppercase" }} />
          <Typography variant="body2" color="text.secondary" sx={{ display: { xs: "none", md: "block" } }}>
            {user.email}
          </Typography>
          <Button color="inherit" onClick={logout} sx={{ minWidth: 0 }} aria-label="log out">
            <LogoutIcon fontSize="small" />
            <Box component="span" sx={{ display: { xs: "none", sm: "inline" }, ml: 0.5 }}>
              Log out
            </Box>
          </Button>
        </Toolbar>
      </AppBar>

      {hasNav &&
        (isDesktop ? (
          <Drawer
            variant="permanent"
            sx={{
              width: DRAWER_WIDTH,
              flexShrink: 0,
              "& .MuiDrawer-paper": { width: DRAWER_WIDTH, boxSizing: "border-box" },
            }}
          >
            {drawerContent}
          </Drawer>
        ) : (
          <Drawer
            variant="temporary"
            open={mobileOpen}
            onClose={() => setMobileOpen(false)}
            ModalProps={{ keepMounted: true }}
            sx={{ "& .MuiDrawer-paper": { width: DRAWER_WIDTH, boxSizing: "border-box" } }}
          >
            {drawerContent}
          </Drawer>
        ))}

      <Box component="main" sx={{ flexGrow: 1, p: { xs: 2, md: 3 }, minWidth: 0 }}>
        <Toolbar /> {/* spacer for the fixed AppBar */}
        {children}
      </Box>
    </Box>
  );
}
