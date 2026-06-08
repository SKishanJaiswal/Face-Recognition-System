// ===================== GLOBALS =====================
let detecting = false;

let emotionLabels = ['Angry', 'Disgust', 'Fear', 'Happy', 'Sad', 'Surprise', 'Neutral'];
let chart = null;

// ===================== BAR CHART =====================
const ctx = document.getElementById('barChart').getContext('2d');

chart = new Chart(ctx, {
    type: 'bar',
    data: {
        labels: emotionLabels,
        datasets: [{
            label: 'Probability',
            data: Array(emotionLabels.length).fill(0),
            backgroundColor: 'rgba(255, 206, 86, 0.7)',
            borderColor: 'rgba(255, 206, 86, 1)',
            borderWidth: 1
        }]
    },
    options: {
        indexAxis: 'y',
        scales: {
            x: { min: 0, max: 1 }
        },
        plugins: { legend: { display: false } }
    }
});

// ===================== VIDEO FEED =====================
const videoElement = document.getElementById('videoFeed');
videoElement.src = '/video_feed';

// ===================== FACE PREVIEW =====================
const faceElement = document.getElementById('facePreview');

function updateFace() {
    faceElement.src = `/face?${Date.now()}`;
}

// ===================== PROBABILITIES =====================
function updateProbabilities() {
    fetch('/probabilities')
        .then(res => res.json())
        .then(data => {
            chart.data.datasets[0].data = emotionLabels.map(label => data[label] || 0);
            chart.update();
        });
}

// ===================== DETECTION RESULT =====================
const messageElement = document.getElementById('message');
const songsElement = document.getElementById('songs');

function fetchResult() {
    fetch('/result')
        .then(res => res.json())
        .then(data => {

            if (data.status === 'detecting') {
                messageElement.innerText = 'Detecting emotion...';
                songsElement.innerHTML = '';
            }

            else if (data.status === 'done') {

                detecting = false; // stop live polling

                messageElement.innerText = data.message;

                // Fetch songs from backend
                fetch('/songs')
                    .then(res => res.json())
                    .then(songs => {

                        songsElement.innerHTML = '';

                        songs.forEach(song => {

                            const li = document.createElement('li');

                            const a = document.createElement('a');
                            a.href = song.youtube_link + "&autoplay=1";
                            a.target = "_blank";
                            a.innerText = `${song.title} – ${song.artist}`;

                            li.appendChild(a);
                            songsElement.appendChild(li);
                        });
                    });
            }
        });
}

// ===================== START/RESTART DETECTION =====================
document.getElementById('restartBtn').addEventListener('click', () => {

    detecting = true;

    messageElement.innerText = 'Detecting emotion...';
    songsElement.innerHTML = '';

    // reset chart
    chart.data.datasets[0].data = Array(emotionLabels.length).fill(0);
    chart.update();

    fetch('/restart', { method: 'POST' }).then(() => {
        setTimeout(fetchResult, 500);
    });
});

// ===================== LIVE UPDATES =====================
setInterval(() => {
    if (detecting) {
        updateProbabilities();
        updateFace();
        fetchResult();
    }
}, 500);