import { createBrowserRouter, Navigate, Outlet } from "react-router-dom"
import { AppLayout } from "@/layouts/app-layout"
import AssistantLesson from "@/pages/assistant-lesson"
import AssistantPage from "@/pages/assistant"
import LessonsPage from "@/pages/lessons"
import ArtifactsPage from "@/pages/artifacts"
import BrowsePage from "@/pages/browse"
import DashboardPage from "@/pages/dashboard"
import KnowledgePage from "@/pages/knowledge"
import PracticePage from "@/pages/practice"
import ReviewPage from "@/pages/review"
import LibraryPage from "@/pages/library"
import MaterialCenter from "@/pages/material-center"
import GenerationTasks from "@/pages/generation-tasks"
import RecordsPage from "@/pages/records"
import SettingsPage from "@/pages/settings"
import ModelSettings from "@/pages/model-settings"
import TasksPage from "@/pages/tasks"

function Root(){return <AppLayout><Outlet/></AppLayout>}
export const router=createBrowserRouter([{element:<Root/>,children:[
 {path:"/",element:<Navigate to="/home" replace/>},
 {path:"/home",element:<DashboardPage/>},
 {path:"/materials",element:<MaterialCenter/>,children:[
  {index:true,element:<Navigate to="library" replace/>},
  {path:"library",element:<LibraryPage/>},
  {path:"sources",element:<BrowsePage/>},
  {path:"downloads",element:<TasksPage/>},
  {path:"generation",element:<GenerationTasks/>},
  {path:"records",element:<RecordsPage/>},
 ]},
 {path:"/library",element:<Navigate to="/materials/library" replace/>},
 {path:"/browse",element:<Navigate to="/materials/sources" replace/>},
 {path:"/knowledge",element:<KnowledgePage/>},
 {path:"/studio",element:<ArtifactsPage/>},
 {path:"/artifacts",element:<Navigate to="/studio" replace/>},
 {path:"/lessons",element:<LessonsPage/>},
 {path:"/lessons/:id",element:<LessonsPage/>},
 {path:"/assistant",element:<AssistantPage/>},
 {path:"/assistant/lessons/:id",element:<AssistantLesson/>},
 {path:"/practice",element:<PracticePage/>},
 {path:"/review",element:<ReviewPage/>},
 {path:"/tasks",element:<Navigate to="/materials/downloads" replace/>},
 {path:"/records",element:<Navigate to="/materials/records" replace/>},
 {path:"/settings",element:<SettingsPage/>},
 {path:"/models",element:<ModelSettings/>},
]}])
