@{
    ExcludeRules = @('PSAvoidUsingWriteHost', 'PSAvoidUsingInvokeExpression', 'PSUseShouldProcessForStateChangingFunctions', 'PSUseApprovedVerbs')
    Rules = @{
        PSAvoidUsingCmdletAliases = @{
            allowlist = @('irm', 'iex')
        }
    }
}
