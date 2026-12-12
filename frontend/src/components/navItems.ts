import { MessageSquareText, FileText, BarChart3, History, Settings, type LucideIcon } from 'lucide-react';
import type { Dictionary } from '../i18n/bg';

export interface NavItem {
  to: string;
  /** Key of the page's name in the dictionary's `nav` */
  key: Exclude<keyof Dictionary['nav'], 'recentChats'>;
  icon: LucideIcon;
}

export const NAV_ITEMS: NavItem[] = [
  { to: '/chat', key: 'chat', icon: MessageSquareText },
  { to: '/documents', key: 'documents', icon: FileText },
  { to: '/statistics', key: 'statistics', icon: BarChart3 },
  { to: '/history', key: 'history', icon: History },
  { to: '/settings', key: 'settings', icon: Settings },
];
