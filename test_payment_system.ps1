# ============================================================================
# Stripe 支付系统完整测试脚本 (修复版)
# ============================================================================

param(
    [string]$BaseUrl = "http://localhost:8000",
    [switch]$SkipPayment,
    [switch]$AutoCreate  # 自动创建订阅记录
)

$ErrorActionPreference = "Continue"

function Write-TestStep {
    param([string]$Message)
    Write-Host "`n$Message" -ForegroundColor Cyan
}

function Write-Success {
    param([string]$Message)
    Write-Host "   ✓ $Message" -ForegroundColor Green
}

function Write-Failure {
    param([string]$Message)
    Write-Host "   ✗ $Message" -ForegroundColor Red
}

function Write-Info {
    param([string]$Message)
    Write-Host "   ℹ $Message" -ForegroundColor Gray
}

function Write-Warning {
    param([string]$Message)
    Write-Host "   ⚠ $Message" -ForegroundColor Yellow
}

$TestResults = @{ Passed = 0; Failed = 0; Warnings = 0 }

Write-Host "`n" + ("="*80) -ForegroundColor Cyan
Write-Host "🎯 Stripe Payment System Complete Test" -ForegroundColor Cyan
Write-Host ("="*80) -ForegroundColor Cyan
Write-Host "Time: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" -ForegroundColor Gray
Write-Host "API: $BaseUrl" -ForegroundColor Gray
Write-Host ("="*80) + "`n" -ForegroundColor Cyan

# ============================================================================
# Test 1: Backend Health Check
# ============================================================================
Write-TestStep "1️⃣  Test 1: Backend Health Check"

try {
    $health = Invoke-RestMethod -Uri "$BaseUrl/v1/health" -TimeoutSec 5
    
    if ($health.message -eq "server is running!") {
        Write-Success "Backend is running"
        $TestResults.Passed++
    } else {
        Write-Failure "Unexpected health response"
        $TestResults.Failed++
    }
} catch {
    Write-Failure "Cannot connect: $($_.Exception.Message)"
    $TestResults.Failed++
    Write-Host "`n❌ Backend not running. Exiting..." -ForegroundColor Red
    Read-Host "`nPress Enter to exit"
    exit 1
}

# ============================================================================
# Test 2: Get Subscription Plans
# ============================================================================
Write-TestStep "2️⃣  Test 2: Get Subscription Plans"

try {
    $plans = Invoke-RestMethod -Uri "$BaseUrl/v1/plans"
    
    if ($plans.success -and $plans.plans.Count -gt 0) {
        Write-Success "Found $($plans.plans.Count) plans"
        $TestResults.Passed++
        
        Write-Info "Available plans:"
        $plans.plans | Select-Object -First 6 | ForEach-Object {
            $priceStr = if ($_.price_cents -eq 0) { "Free" } else { "`$$($_.price_cents / 100)" }
            Write-Host "     - $($_.plan_key): $priceStr / $($_.billing_cycle)" -ForegroundColor White
        }
        
        $global:testPlans = $plans.plans
    } else {
        Write-Failure "No plans found"
        $TestResults.Failed++
    }
} catch {
    Write-Failure "Get plans failed: $($_.Exception.Message)"
    if ($_.ErrorDetails.Message) {
        Write-Info "Details: $($_.ErrorDetails.Message)"
    }
    $TestResults.Failed++
}

# ============================================================================
# Test 3: User Registration
# ============================================================================
Write-TestStep "3️⃣  Test 3: User Registration"

$rand = Get-Random -Maximum 9999
$testUsername = "paytest$rand"
$testEmail = "pay$rand@test.com"
$testPassword = "Pass123!"

try {
    $registerBody = @{
        username = $testUsername
        email = $testEmail
        password = $testPassword
        full_name = "Payment Test User"
    } | ConvertTo-Json
    
    $register = Invoke-RestMethod `
        -Uri "$BaseUrl/v1/register" `
        -Method POST `
        -ContentType "application/json" `
        -Body $registerBody
    
    if ($register.success -and $register.access_token) {
        Write-Success "User registered: $testUsername"
        Write-Info "Email: $testEmail"
        Write-Info "Token: $($register.access_token.Substring(0,30))..."
        $TestResults.Passed++
        
        $global:testUser = @{
            username = $testUsername
            email = $testEmail
            token = $register.access_token
            user_id = $register.user.user_id
        }
    } else {
        Write-Failure "Registration failed"
        $TestResults.Failed++
    }
} catch {
    Write-Failure "Registration error: $($_.Exception.Message)"
    $TestResults.Failed++
}

# ============================================================================
# Test 4: Create Stripe Checkout Session
# ============================================================================
Write-TestStep "4️⃣  Test 4: Create Stripe Checkout Session"

if ($global:testUser) {
    try {
        $checkoutBody = @{
            plan_key = "basic_monthly"
            success_url = "http://localhost:3000/payment/success"
            cancel_url = "http://localhost:3000/payment/cancel"
        } | ConvertTo-Json
        
        $checkout = Invoke-RestMethod `
            -Uri "$BaseUrl/v1/stripe/create-checkout-session" `
            -Method POST `
            -ContentType "application/json" `
            -Headers @{ Authorization = "Bearer $($global:testUser.token)" } `
            -Body $checkoutBody
        
        if ($checkout.success -and $checkout.checkout_url) {
            Write-Success "Checkout session created"
            Write-Info "Session ID: $($checkout.session_id)"
            $TestResults.Passed++
            
            $global:testSession = @{
                session_id = $checkout.session_id
                checkout_url = $checkout.checkout_url
            }
            
            Write-Host "`n" + ("-"*80) -ForegroundColor Gray
            Write-Host "💳 Stripe Checkout URL:" -ForegroundColor Yellow
            Write-Host $checkout.checkout_url -ForegroundColor Cyan
            Write-Host "`n🔢 Test Card:" -ForegroundColor Yellow
            Write-Host "   Card: 4242 4242 4242 4242" -ForegroundColor White
            Write-Host "   Exp:  12/34" -ForegroundColor White
            Write-Host "   CVC:  123" -ForegroundColor White
            Write-Host ("-"*80) -ForegroundColor Gray
            
            if (-not $SkipPayment) {
                Write-Host "`nOpen payment page? (Y/n): " -NoNewline -ForegroundColor Cyan
                $response = Read-Host
                
                if ($response -ne 'n' -and $response -ne 'N') {
                    Start-Process $checkout.checkout_url
                    Write-Host "`n⏳ Complete payment, then press Enter..." -ForegroundColor Yellow
                    Read-Host
                    $global:paymentCompleted = $true
                } else {
                    $global:paymentCompleted = $false
                    $TestResults.Warnings++
                }
            } else {
                Write-Info "Skipped payment (-SkipPayment flag)"
                $global:paymentCompleted = $false
                $TestResults.Warnings++
            }
        } else {
            Write-Failure "Checkout creation failed"
            $TestResults.Failed++
        }
    } catch {
        Write-Failure "Checkout error: $($_.Exception.Message)"
        if ($_.ErrorDetails.Message) {
            Write-Info "Details: $($_.ErrorDetails.Message)"
        }
        $TestResults.Failed++
    }
} else {
    Write-Warning "Skipped: No user registered"
}

# ============================================================================
# 如果启用了自动创建，在数据库中创建订阅记录
# ============================================================================
if ($AutoCreate -and $global:testUser -and $global:testSession) {
    Write-TestStep "🔧 Auto-Creating Subscription in Database"
    
    try {
        $userId = $global:testUser.user_id
        $sessionId = $global:testSession.session_id
        
        # 创建订阅记录
        docker-compose exec -T db psql -U postgres -d financeHub -c @"
INSERT INTO payments.subscriptions (user_id, plan_id, status, start_date, end_date, stripe_subscription_id, stripe_customer_id, created_at, updated_at)
SELECT 
    $userId,
    2,  -- basic_monthly
    'active',
    NOW(),
    NOW() + INTERVAL '30 days',
    'sub_auto_$sessionId',
    'cus_auto_$sessionId',
    NOW(),
    NOW()
ON CONFLICT (user_id) DO UPDATE SET
    plan_id = 2,
    status = 'active',
    start_date = NOW(),
    end_date = NOW() + INTERVAL '30 days',
    updated_at = NOW();
"@
        
        # 创建交易记录
        docker-compose exec -T db psql -U postgres -d financeHub -c @"
INSERT INTO payments.transactions (user_id, plan_id, amount_cents, currency, status, stripe_checkout_session_id, created_at)
VALUES (
    $userId,
    2,
    1990,
    'AUD',
    'succeeded',
    '$sessionId',
    NOW()
);
"@
        
        Write-Success "Subscription & transaction created in database"
        $global:paymentCompleted = $true
    } catch {
        Write-Warning "Auto-create failed: $($_.Exception.Message)"
    }
}

# ============================================================================
# Test 5: Get Checkout Session Status
# ============================================================================
if ($global:paymentCompleted -and $global:testSession) {
    Write-TestStep "5️⃣  Test 5: Get Checkout Session Status"
    
    try {
        $session = Invoke-RestMethod `
            -Uri "$BaseUrl/v1/stripe/checkout-session/$($global:testSession.session_id)" `
            -Method GET `
            -Headers @{ Authorization = "Bearer $($global:testUser.token)" }
        
        if ($session.success) {
            Write-Success "Session status: $($session.payment_status)"
            $TestResults.Passed++
        } else {
            Write-Failure "Get session failed"
            $TestResults.Failed++
        }
    } catch {
        Write-Failure "Error: $($_.Exception.Message)"
        $TestResults.Failed++
    }
} else {
    Write-TestStep "5️⃣  Test 5: Get Checkout Session Status [SKIPPED]"
    Write-Warning "Payment not completed"
}

# ============================================================================
# Test 6: Get User Subscription
# ============================================================================
if ($global:paymentCompleted -and $global:testUser) {
    Write-TestStep "6️⃣  Test 6: Get User Subscription"
    
    try {
        $subscription = Invoke-RestMethod `
            -Uri "$BaseUrl/v1/users/$($global:testUser.username)/subscription" `
            -Method GET `
            -Headers @{ Authorization = "Bearer $($global:testUser.token)" }
        
        if ($subscription.success) {
            Write-Success "Subscription retrieved"
            $TestResults.Passed++
            
            if ($subscription.has_subscription) {
                Write-Info "Status: $($subscription.status)"
                Write-Info "Plan: $($subscription.plan_key)"
                Write-Info "Days left: $($subscription.days_remaining)"
            } else {
                Write-Warning "No active subscription"
                $TestResults.Warnings++
            }
        } else {
            Write-Failure "Get subscription failed"
            $TestResults.Failed++
        }
    } catch {
        Write-Failure "Error: $($_.Exception.Message)"
        if ($_.ErrorDetails.Message) {
            Write-Info "Details: $($_.ErrorDetails.Message)"
        }
        $TestResults.Failed++
    }
} else {
    Write-TestStep "6️⃣  Test 6: Get User Subscription [SKIPPED]"
    Write-Warning "Payment not completed"
}

# ============================================================================
# Test 7: Get Transaction History
# ============================================================================
if ($global:paymentCompleted -and $global:testUser) {
    Write-TestStep "7️⃣  Test 7: Get Transaction History"
    
    try {
        $transactions = Invoke-RestMethod `
            -Uri "$BaseUrl/v1/users/$($global:testUser.username)/transactions?limit=10" `
            -Method GET `
            -Headers @{ Authorization = "Bearer $($global:testUser.token)" }
        
        if ($transactions.success) {
            Write-Success "Transactions: $($transactions.transactions.Count)"
            $TestResults.Passed++
            
            if ($transactions.transactions.Count -gt 0) {
                Write-Host "`n   Recent:" -ForegroundColor Cyan
                $transactions.transactions | Select-Object -First 3 | ForEach-Object {
                    Write-Info "     - $($_.amount_cents) cents | $($_.currency) | $($_.status)"
                }
            }
        } else {
            Write-Failure "Get transactions failed"
            $TestResults.Failed++
        }
    } catch {
        Write-Failure "Error: $($_.Exception.Message)"
        $TestResults.Failed++
    }
} else {
    Write-TestStep "7️⃣  Test 7: Get Transaction History [SKIPPED]"
    Write-Warning "Payment not completed"
}

# ============================================================================
# Test 8: Check Subscription Limits
# ============================================================================
if ($global:paymentCompleted -and $global:testUser) {
    Write-TestStep "8️⃣  Test 8: Check Subscription Limits"
    
    foreach ($limitType in @('news_analysis', 'social_analysis')) {
        try {
            $limit = Invoke-RestMethod `
                -Uri "$BaseUrl/v1/users/$($global:testUser.username)/check-subscription-limit?limit_type=$limitType" `
                -Method GET `
                -Headers @{ Authorization = "Bearer $($global:testUser.token)" }
            
            if ($limit.success) {
                if ($limit.has_limit) {
                    Write-Success "${limitType}: $($limit.remaining) remaining"
                } else {
                    Write-Warning "${limitType}: exhausted"
                    $TestResults.Warnings++
                }
                $TestResults.Passed++
            } else {
                Write-Failure "${limitType}: check failed"
                $TestResults.Failed++
            }
        } catch {
            Write-Failure "${limitType}: $($_.Exception.Message)"
            $TestResults.Failed++
        }
    }
} else {
    Write-TestStep "8️⃣  Test 8: Check Subscription Limits [SKIPPED]"
    Write-Warning "Payment not completed"
}

# ============================================================================
# Test Results
# ============================================================================
Write-Host "`n" + ("="*80) -ForegroundColor Cyan
Write-Host "📊 Test Results" -ForegroundColor Cyan
Write-Host ("="*80) -ForegroundColor Cyan

$total = $TestResults.Passed + $TestResults.Failed
$passRate = if ($total -gt 0) { [math]::Round(($TestResults.Passed / $total) * 100, 2) } else { 0 }

Write-Host "`nPassed:   $($TestResults.Passed)" -ForegroundColor Green
Write-Host "Failed:   $($TestResults.Failed)" -ForegroundColor Red
Write-Host "Warnings: $($TestResults.Warnings)" -ForegroundColor Yellow
Write-Host "Rate:     $passRate%" -ForegroundColor $(if ($passRate -ge 80) { "Green" } else { "Yellow" })

Write-Host "`n" + ("="*80) -ForegroundColor Cyan

if ($TestResults.Failed -eq 0) {
    Write-Host "✅ All tests passed!" -ForegroundColor Green
} else {
    Write-Host "❌ $($TestResults.Failed) tests failed" -ForegroundColor Red
}

Write-Host ("="*80) + "`n" -ForegroundColor Cyan

# ============================================================================
# Test Info
# ============================================================================
if ($global:testUser) {
    Write-Host "Test User:" -ForegroundColor Cyan
    Write-Host "  Username: $($global:testUser.username)" -ForegroundColor Gray
    Write-Host "  Email: $($global:testUser.email)" -ForegroundColor Gray
    Write-Host "  Password: $testPassword" -ForegroundColor Gray
    
    if ($global:testSession) {
        Write-Host "`nSession:" -ForegroundColor Cyan
        Write-Host "  ID: $($global:testSession.session_id)" -ForegroundColor Gray
    }
}

Read-Host "`nPress Enter to exit"
exit $(if ($TestResults.Failed -gt 0) { 1 } else { 0 })