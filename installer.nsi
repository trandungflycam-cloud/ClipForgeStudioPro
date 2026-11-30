Unicode True
!include "MUI2.nsh"
Name "ClipForge Studio Pro 1.5"
OutFile "ClipForgeStudioPro_Setup_1.5.exe"
InstallDir "$LOCALAPPDATA\Programs\ClipForgeStudioPro"
RequestExecutionLevel user
Icon "assets\clipforge.ico"
UninstallIcon "assets\clipforge.ico"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Vietnamese"
Section "Install"
  SetOutPath "$INSTDIR"
  File /r "dist\ClipForgeStudioPro\*.*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateDirectory "$SMPROGRAMS\ClipForge Studio Pro"
  CreateShortcut "$SMPROGRAMS\ClipForge Studio Pro\ClipForge Studio Pro.lnk" "$INSTDIR\ClipForgeStudioPro.exe" "" "$INSTDIR\ClipForgeStudioPro.exe" 0
  CreateShortcut "$DESKTOP\ClipForge Studio Pro.lnk" "$INSTDIR\ClipForgeStudioPro.exe" "" "$INSTDIR\ClipForgeStudioPro.exe" 0
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\ClipForgeStudioPro" "DisplayName" "ClipForge Studio Pro 1.5"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\ClipForgeStudioPro" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\ClipForgeStudioPro" "DisplayIcon" "$INSTDIR\ClipForgeStudioPro.exe"
SectionEnd
Section "Uninstall"
  Delete "$DESKTOP\ClipForge Studio Pro.lnk"
  RMDir /r "$SMPROGRAMS\ClipForge Studio Pro"
  RMDir /r "$INSTDIR"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\ClipForgeStudioPro"
SectionEnd
