import {defineConfig} from '@playwright/test';
import {existsSync} from 'node:fs';
const edge = 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';
export default defineConfig({
  testDir:'./tests', workers:1,timeout:65000,expect:{timeout:10000},reporter:'list',
  use:{baseURL:process.env.PLAYWRIGHT_BASE_URL||'http://127.0.0.1:3432', viewport:{width:1440,height:960},browserName:'chromium',launchOptions:{executablePath:process.env.PLAYWRIGHT_EXECUTABLE_PATH||(process.platform==='win32'&&existsSync(edge)?edge:undefined)}}
});