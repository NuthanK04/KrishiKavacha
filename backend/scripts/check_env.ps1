# Verifies the KrishiKavach development toolchain on Windows.
# Run from the project root:  .\backend\scripts\check_env.ps1

$tools = @(
    @{ Name = "Python";     Cmd = "py";   Args = @("--version");      Need = "3.12 or newer" },
    @{ Name = "Node.js";    Cmd = "node"; Args = @("--version");      Need = "20 LTS or newer (needed in Phase 7)" },
    @{ Name = "npm";        Cmd = "npm";  Args = @("--version");      Need = "10 or newer" },
    @{ Name = "Git";        Cmd = "git";  Args = @("--version");      Need = "any recent version" },
    @{ Name = "PostgreSQL"; Cmd = "psql"; Args = @("--version");      Need = "16 or newer (needed in Phase 3)" }
)

foreach ($t in $tools) {
    $found = Get-Command $t.Cmd -ErrorAction SilentlyContinue
    if ($found) {
        $version = & $t.Cmd @($t.Args) 2>&1 | Select-Object -First 1
        Write-Host ("[OK]      {0,-11} {1}" -f $t.Name, $version) -ForegroundColor Green
    } else {
        Write-Host ("[MISSING] {0,-11} need {1}" -f $t.Name, $t.Need) -ForegroundColor Yellow
    }
}

if (Get-Command py -ErrorAction SilentlyContinue) {
    Write-Host "`nPython installs found by the py launcher:"
    py -0
}
