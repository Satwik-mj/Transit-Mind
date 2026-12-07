package com.transitmind.core.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp

object TransitColors {
    val TealPrimary = Color(0xFF086E7D)
    val TealDark = Color(0xFF054B56)
    val TealContainer = Color(0xFFD4F1F4)
    val NavySecondary = Color(0xFF1A3A5C)
    val SurfaceBg = Color(0xFFF3F6FA)
    val CardBg = Color(0xFFFFFFFF)
    val CardBorder = Color(0xFFE1E8F0)
    val MutedText = Color(0xFF5D6D7E)

    val CrowdLow = Color(0xFF0E8A5D)
    val CrowdLowBg = Color(0xFFE3F7EE)
    val CrowdMedium = Color(0xFFB45309)
    val CrowdMediumBg = Color(0xFFFEF3C7)
    val CrowdHigh = Color(0xFFC2410C)
    val CrowdHighBg = Color(0xFFFFEDD5)
    val CrowdFull = Color(0xFFB91C1C)
    val CrowdFullBg = Color(0xFFFEE2E2)
}

private val LightColorScheme = lightColorScheme(
    primary = TransitColors.TealPrimary,
    onPrimary = Color.White,
    primaryContainer = TransitColors.TealContainer,
    onPrimaryContainer = TransitColors.TealDark,
    secondary = TransitColors.NavySecondary,
    onSecondary = Color.White,
    background = TransitColors.SurfaceBg,
    onBackground = Color(0xFF102030),
    surface = TransitColors.SurfaceBg,
    onSurface = Color(0xFF102030),
    surfaceVariant = Color(0xFFE8EEF5),
    onSurfaceVariant = TransitColors.MutedText,
    outline = TransitColors.CardBorder,
)

@Composable
fun TransitMindTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = LightColorScheme,
        content = content,
    )
}

fun crowdColor(level: String): Pair<Color, Color> = when (level.uppercase()) {
    "LOW" -> TransitColors.CrowdLow to TransitColors.CrowdLowBg
    "MEDIUM" -> TransitColors.CrowdMedium to TransitColors.CrowdMediumBg
    "HIGH" -> TransitColors.CrowdHigh to TransitColors.CrowdHighBg
    "FULL" -> TransitColors.CrowdFull to TransitColors.CrowdFullBg
    else -> TransitColors.TealPrimary to TransitColors.TealContainer
}

@Composable
fun TransitCard(
    modifier: Modifier = Modifier,
    onClick: (() -> Unit)? = null,
    content: @Composable ColumnScope.() -> Unit,
) {
    val shape = RoundedCornerShape(16.dp)
    val colors = CardDefaults.cardColors(containerColor = TransitColors.CardBg)
    val border = BorderStroke(1.dp, TransitColors.CardBorder)
    if (onClick != null) {
        Card(
            onClick = onClick,
            modifier = modifier.fillMaxWidth(),
            shape = shape,
            colors = colors,
            border = border,
            elevation = CardDefaults.cardElevation(defaultElevation = 1.dp),
        ) {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp), content = content)
        }
    } else {
        Card(
            modifier = modifier.fillMaxWidth(),
            shape = shape,
            colors = colors,
            border = border,
            elevation = CardDefaults.cardElevation(defaultElevation = 1.dp),
        ) {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp), content = content)
        }
    }
}

@Composable
fun CrowdBadge(level: String, text: String = level) {
    val (fg, bg) = crowdColor(level)
    Surface(
        color = bg,
        shape = RoundedCornerShape(20.dp),
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 10.dp, vertical = 4.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(5.dp),
        ) {
            Box(Modifier.size(7.dp).clip(CircleShape).background(fg))
            Text(
                text = text,
                color = fg,
                style = MaterialTheme.typography.labelMedium,
                fontWeight = FontWeight.SemiBold,
            )
        }
    }
}

@Composable
fun OccupancyBar(
    occupancy: Int,
    capacity: Int,
    crowdLevel: String,
    modifier: Modifier = Modifier,
) {
    val (fg, bg) = crowdColor(crowdLevel)
    val ratio = if (capacity > 0) (occupancy.toFloat() / capacity).coerceIn(0f, 1f) else 0f
    LinearProgressIndicator(
        progress = { ratio },
        modifier = modifier
            .fillMaxWidth()
            .height(8.dp)
            .clip(RoundedCornerShape(4.dp)),
        color = fg,
        trackColor = bg,
    )
}

@Composable
fun SectionHeader(title: String, subtitle: String? = null) {
    Column(verticalArrangement = Arrangement.spacedBy(3.dp)) {
        Text(
            text = title,
            style = MaterialTheme.typography.headlineSmall,
            fontWeight = FontWeight.Bold,
            color = MaterialTheme.colorScheme.onBackground,
        )
        if (!subtitle.isNullOrBlank()) {
            Text(
                text = subtitle,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}
